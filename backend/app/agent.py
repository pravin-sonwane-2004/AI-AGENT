import json
from datetime import date
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import upsert_interaction
from app.schemas import ChatResponse, InteractionDraft, ToolCallView, timestamp
from app.tools import TOOLS


class MissingGroqKeyError(RuntimeError):
    pass


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    draft: dict[str, Any]
    tool_events: list[dict[str, Any]]


class HcpAgentService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.sessions: dict[str, InteractionDraft] = {}
        self.graph = self._build_graph()

    def _llm(self, with_tools: bool = False):
        if not self.settings.groq_api_key:
            raise MissingGroqKeyError("GROQ_API_KEY is required for the LangGraph agent.")

        llm = ChatGroq(
            groq_api_key=self.settings.groq_api_key,
            model=self.settings.groq_model,
            temperature=0,
        )
        return llm.bind_tools(TOOLS) if with_tools else llm

    def _build_graph(self):
        builder = StateGraph(AgentState)
        builder.add_node("agent", self._agent_node)
        builder.add_node("tools", ToolNode(TOOLS))
        builder.add_node("apply_tool_results", self._apply_tool_results)
        builder.add_node("respond", self._respond_node)

        builder.add_edge(START, "agent")
        builder.add_conditional_edges("agent", self._route_after_agent, {"tools": "tools", "end": END})
        builder.add_edge("tools", "apply_tool_results")
        builder.add_edge("apply_tool_results", "respond")
        builder.add_edge("respond", END)
        return builder.compile()

    def _agent_node(self, state: AgentState) -> dict[str, list[AIMessage]]:
        response = self._llm(with_tools=True).invoke(state["messages"])
        return {"messages": [response]}

    @staticmethod
    def _route_after_agent(state: AgentState) -> str:
        last_message = state["messages"][-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            return "tools"
        return "end"

    @staticmethod
    def _read_tool_payload(message: ToolMessage) -> dict[str, Any] | None:
        try:
            return json.loads(str(message.content))
        except json.JSONDecodeError:
            return None

    @staticmethod
    def _merge_patch(draft: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        next_draft = {**draft}
        patch = payload.get("patch", {})
        metadata = payload.get("metadata", {})
        merge_fields = set(metadata.get("merge_fields", []))

        for field in metadata.get("clear_fields", []):
            if isinstance(next_draft.get(field), list):
                next_draft[field] = []
            elif field in next_draft:
                next_draft[field] = None

        for key, value in patch.items():
            if key in merge_fields and isinstance(value, list):
                existing = next_draft.get(key) or []
                next_draft[key] = list(dict.fromkeys([*existing, *value]))
            else:
                next_draft[key] = value

        next_draft["updated_at"] = timestamp()
        return next_draft

    def _apply_tool_results(self, state: AgentState) -> dict[str, Any]:
        draft = state["draft"]
        events: list[dict[str, Any]] = []

        for message in state["messages"]:
            if not isinstance(message, ToolMessage):
                continue
            payload = self._read_tool_payload(message)
            if not payload:
                continue
            draft = self._merge_patch(draft, payload)
            events.append(payload)

        return {"draft": draft, "tool_events": events}

    def _respond_node(self, state: AgentState) -> dict[str, list[AIMessage]]:
        last_user_message = next(
            (message.content for message in reversed(state["messages"]) if isinstance(message, HumanMessage)),
            "",
        )
        response = self._llm().invoke(
            [
                SystemMessage(
                    content=(
                        "You are the AI assistant operating an AI-first HCP CRM log interaction screen. "
                        "The form is read-only to the human user, so summarize only what you changed through tools. "
                        "Be concise, mention missing critical fields when useful, and never ask the user to type into the form."
                    )
                ),
                HumanMessage(
                    content=json.dumps(
                        {
                            "user_message": last_user_message,
                            "tool_events": state["tool_events"],
                            "current_draft": state["draft"],
                        },
                        indent=2,
                    )
                ),
            ]
        )
        return {"messages": [response]}

    def _system_prompt(self, draft: InteractionDraft) -> str:
        return (
            "You are a LangGraph tool-calling agent for an AI-first life sciences CRM HCP module. "
            "Use tools whenever the user asks to log, correct, add materials, plan follow-up, or save an interaction. "
            "Prefer log_interaction for a new visit note, edit_interaction for corrections, "
            "record_materials for additional brochures/studies/samples, plan_follow_up for next actions, "
            "and save_interaction only when the user asks to save, submit, or finalize. "
            "Do not invent unknown facts. Extract only what the user states or what is clearly implied. "
            f"Resolve relative dates using today's date: {date.today().isoformat()}. "
            "Dates must be ISO YYYY-MM-DD. Preserve existing draft values unless the user corrects them. "
            "Current draft JSON:\n"
            f"{draft.model_dump_json(indent=2)}"
        )

    def get_draft(self, session_id: str) -> InteractionDraft:
        return self.sessions.setdefault(session_id, InteractionDraft(updated_at=timestamp()))

    def reset(self, session_id: str) -> InteractionDraft:
        draft = InteractionDraft(updated_at=timestamp())
        self.sessions[session_id] = draft
        return draft

    def handle_message(self, db: Session, session_id: str, message: str) -> ChatResponse:
        draft = self.get_draft(session_id)
        result = self.graph.invoke(
            {
                "messages": [
                    SystemMessage(content=self._system_prompt(draft)),
                    HumanMessage(content=message),
                ],
                "draft": draft.model_dump(),
                "tool_events": [],
            }
        )

        next_draft = InteractionDraft.model_validate(result["draft"])
        tool_events = result.get("tool_events", [])

        if any(event.get("metadata", {}).get("should_save") for event in tool_events):
            saved = upsert_interaction(db, next_draft)
            next_draft.interaction_id = saved.id
            next_draft.saved = True
            next_draft.updated_at = timestamp()

        self.sessions[session_id] = next_draft

        last_ai = next(
            (message for message in reversed(result["messages"]) if isinstance(message, AIMessage) and message.content),
            None,
        )
        assistant_text = str(last_ai.content) if last_ai else "Done."

        return ChatResponse(
            session_id=session_id,
            assistant=assistant_text,
            draft=next_draft,
            tool_calls=[
                ToolCallView(
                    name=event.get("name", "unknown_tool"),
                    action=event.get("action", "unknown_action"),
                    message=event.get("message", ""),
                    patch=event.get("patch", {}),
                )
                for event in tool_events
            ],
        )


agent_service = HcpAgentService()
