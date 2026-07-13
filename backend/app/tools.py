import json
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field


def _compact(values: dict) -> dict:
    return {
        key: value
        for key, value in values.items()
        if value is not None and value != "" and value != []
    }


def _payload(name: str, action: str, message: str, patch: dict | None = None, **metadata: object) -> str:
    return json.dumps(
        {
            "name": name,
            "action": action,
            "message": message,
            "patch": patch or {},
            "metadata": metadata,
        }
    )


class LogInteractionArgs(BaseModel):
    hcp_name: str | None = Field(default=None, description="Healthcare professional name, including title if available.")
    interaction_date: str | None = Field(default=None, description="Interaction date in ISO YYYY-MM-DD format.")
    interaction_type: str | None = Field(default=None, description="Meeting type such as in-person visit, call, congress, or email.")
    product_discussed: str | None = Field(default=None, description="Product, therapy, or brand discussed.")
    sentiment: Literal["Positive", "Neutral", "Negative", "Mixed"] | None = Field(default=None)
    outcome_status: str | None = Field(default=None, description="Commercial status marker such as Interested, Objection, Follow-up Needed, or Closed.")
    materials_shared: list[str] = Field(default_factory=list, description="Brochures, studies, leave-behinds, or digital assets shared.")
    samples_provided: list[str] = Field(default_factory=list, description="Samples or starter kits provided.")
    summary: str | None = Field(default=None, description="Concise call note summary in one or two sentences.")
    attendees: list[str] = Field(default_factory=list, description="Other people present in the interaction.")


@tool("log_interaction", args_schema=LogInteractionArgs)
def log_interaction(
    hcp_name: str | None = None,
    interaction_date: str | None = None,
    interaction_type: str | None = None,
    product_discussed: str | None = None,
    sentiment: Literal["Positive", "Neutral", "Negative", "Mixed"] | None = None,
    outcome_status: str | None = None,
    materials_shared: list[str] | None = None,
    samples_provided: list[str] | None = None,
    summary: str | None = None,
    attendees: list[str] | None = None,
) -> str:
    """Create or replace the main HCP interaction draft from a user's natural-language visit note."""
    patch = _compact(
        {
            "hcp_name": hcp_name,
            "interaction_date": interaction_date,
            "interaction_type": interaction_type,
            "product_discussed": product_discussed,
            "sentiment": sentiment,
            "outcome_status": outcome_status,
            "materials_shared": materials_shared or [],
            "samples_provided": samples_provided or [],
            "summary": summary,
            "attendees": attendees or [],
            "saved": False,
        }
    )
    return _payload("log_interaction", "create_draft", "Interaction details extracted into the form.", patch)


class EditInteractionArgs(BaseModel):
    hcp_name: str | None = None
    interaction_date: str | None = Field(default=None, description="Corrected date in ISO YYYY-MM-DD format.")
    interaction_type: str | None = None
    product_discussed: str | None = None
    sentiment: Literal["Positive", "Neutral", "Negative", "Mixed"] | None = None
    outcome_status: str | None = None
    materials_shared: list[str] = Field(default_factory=list)
    samples_provided: list[str] = Field(default_factory=list)
    summary: str | None = None
    attendees: list[str] = Field(default_factory=list)
    next_steps: str | None = None
    follow_up_date: str | None = Field(default=None, description="Corrected follow-up date in ISO YYYY-MM-DD format.")
    follow_up_type: str | None = None
    follow_up_owner: str | None = None
    priority: Literal["Low", "Medium", "High"] | None = None
    consent_confirmed: bool | None = None
    clear_fields: list[str] = Field(default_factory=list, description="Draft fields the user explicitly asked to clear.")
    edit_reason: str | None = None


@tool("edit_interaction", args_schema=EditInteractionArgs)
def edit_interaction(
    hcp_name: str | None = None,
    interaction_date: str | None = None,
    interaction_type: str | None = None,
    product_discussed: str | None = None,
    sentiment: Literal["Positive", "Neutral", "Negative", "Mixed"] | None = None,
    outcome_status: str | None = None,
    materials_shared: list[str] | None = None,
    samples_provided: list[str] | None = None,
    summary: str | None = None,
    attendees: list[str] | None = None,
    next_steps: str | None = None,
    follow_up_date: str | None = None,
    follow_up_type: str | None = None,
    follow_up_owner: str | None = None,
    priority: Literal["Low", "Medium", "High"] | None = None,
    consent_confirmed: bool | None = None,
    clear_fields: list[str] | None = None,
    edit_reason: str | None = None,
) -> str:
    """Update only the HCP interaction fields the user corrects, preserving all other draft values."""
    patch = _compact(
        {
            "hcp_name": hcp_name,
            "interaction_date": interaction_date,
            "interaction_type": interaction_type,
            "product_discussed": product_discussed,
            "sentiment": sentiment,
            "outcome_status": outcome_status,
            "materials_shared": materials_shared or [],
            "samples_provided": samples_provided or [],
            "summary": summary,
            "attendees": attendees or [],
            "next_steps": next_steps,
            "follow_up_date": follow_up_date,
            "follow_up_type": follow_up_type,
            "follow_up_owner": follow_up_owner,
            "priority": priority,
            "consent_confirmed": consent_confirmed,
            "saved": False,
        }
    )
    return _payload(
        "edit_interaction",
        "update_fields",
        edit_reason or "Requested corrections applied.",
        patch,
        clear_fields=clear_fields or [],
    )


class RecordMaterialsArgs(BaseModel):
    materials_shared: list[str] = Field(default_factory=list, description="Materials newly shared with the HCP.")
    samples_provided: list[str] = Field(default_factory=list, description="Samples newly provided to the HCP.")
    consent_confirmed: bool | None = Field(default=None, description="Whether required consent for samples/materials was confirmed.")
    channel: str | None = Field(default=None, description="Channel used to share materials, such as print, email, or portal.")


@tool("record_materials", args_schema=RecordMaterialsArgs)
def record_materials(
    materials_shared: list[str] | None = None,
    samples_provided: list[str] | None = None,
    consent_confirmed: bool | None = None,
    channel: str | None = None,
) -> str:
    """Add brochures, studies, samples, or other approved resources shared during the HCP interaction."""
    patch = _compact(
        {
            "materials_shared": materials_shared or [],
            "samples_provided": samples_provided or [],
            "consent_confirmed": consent_confirmed,
            "saved": False,
        }
    )
    message = "Materials and sample activity recorded."
    if channel:
        message = f"Materials and sample activity recorded for {channel}."
    return _payload(
        "record_materials",
        "merge_materials",
        message,
        patch,
        merge_fields=["materials_shared", "samples_provided"],
    )


class PlanFollowUpArgs(BaseModel):
    follow_up_date: str | None = Field(default=None, description="Follow-up date in ISO YYYY-MM-DD format.")
    follow_up_type: str | None = Field(default=None, description="Follow-up mode such as call, email, sample drop, or in-person visit.")
    follow_up_owner: str | None = Field(default=None, description="Rep or team member responsible for the follow-up.")
    next_steps: str | None = Field(default=None, description="Specific next action to take.")
    priority: Literal["Low", "Medium", "High"] | None = Field(default=None)
    outcome_status: str | None = Field(default="Follow-up Scheduled", description="Updated status marker.")


@tool("plan_follow_up", args_schema=PlanFollowUpArgs)
def plan_follow_up(
    follow_up_date: str | None = None,
    follow_up_type: str | None = None,
    follow_up_owner: str | None = None,
    next_steps: str | None = None,
    priority: Literal["Low", "Medium", "High"] | None = None,
    outcome_status: str | None = "Follow-up Scheduled",
) -> str:
    """Create a next-step plan and status marker for a sales follow-up with the HCP."""
    patch = _compact(
        {
            "follow_up_date": follow_up_date,
            "follow_up_type": follow_up_type,
            "follow_up_owner": follow_up_owner,
            "next_steps": next_steps,
            "priority": priority,
            "outcome_status": outcome_status,
            "saved": False,
        }
    )
    return _payload("plan_follow_up", "schedule_follow_up", "Follow-up plan added to the draft.", patch)


class SaveInteractionArgs(BaseModel):
    ready_for_submission: bool = Field(description="True when the user asks to save, submit, or finalize the interaction.")
    submission_note: str | None = Field(default=None, description="Short note about why the draft is ready.")


@tool("save_interaction", args_schema=SaveInteractionArgs)
def save_interaction(ready_for_submission: bool, submission_note: str | None = None) -> str:
    """Persist the current completed HCP interaction draft to the SQL database after the user asks to save."""
    patch = {"saved": ready_for_submission}
    return _payload(
        "save_interaction",
        "persist_record",
        submission_note or "Interaction saved to the database.",
        patch,
        should_save=ready_for_submission,
    )


TOOLS = [log_interaction, edit_interaction, record_materials, plan_follow_up, save_interaction]

