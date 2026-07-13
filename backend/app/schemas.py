from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class InteractionDraft(BaseModel):
    hcp_name: str | None = None
    interaction_date: str | None = None
    interaction_type: str | None = None
    product_discussed: str | None = None
    sentiment: Literal["Positive", "Neutral", "Negative", "Mixed"] | None = None
    outcome_status: str | None = None
    materials_shared: list[str] = Field(default_factory=list)
    samples_provided: list[str] = Field(default_factory=list)
    summary: str | None = None
    attendees: list[str] = Field(default_factory=list)
    next_steps: str | None = None
    follow_up_date: str | None = None
    follow_up_type: str | None = None
    follow_up_owner: str | None = None
    priority: Literal["Low", "Medium", "High"] | None = None
    consent_confirmed: bool | None = None
    interaction_id: int | None = None
    saved: bool = False
    updated_at: str | None = None


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1)


class ToolCallView(BaseModel):
    name: str
    action: str
    message: str
    patch: dict = Field(default_factory=dict)


class ChatResponse(BaseModel):
    session_id: str
    assistant: str
    draft: InteractionDraft
    tool_calls: list[ToolCallView] = Field(default_factory=list)


def timestamp() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"

