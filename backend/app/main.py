from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from groq import APIStatusError, GroqError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.agent import MissingGroqKeyError, agent_service
from app.config import get_settings
from app.database import get_db, init_db
from app.schemas import ChatRequest, ChatResponse, InteractionDraft


settings = get_settings()

app = FastAPI(title="AI-First HCP CRM", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "model": settings.groq_model}


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    try:
        return agent_service.handle_message(db, payload.session_id, payload.message)
    except MissingGroqKeyError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except APIStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Groq API error: {exc}") from exc
    except GroqError as exc:
        raise HTTPException(status_code=502, detail=f"Groq request failed: {exc}") from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail="Database operation failed.") from exc


@app.get("/api/sessions/{session_id}/draft", response_model=InteractionDraft)
def get_draft(session_id: str) -> InteractionDraft:
    return agent_service.get_draft(session_id)


@app.post("/api/sessions/{session_id}/reset", response_model=InteractionDraft)
def reset_draft(session_id: str) -> InteractionDraft:
    return agent_service.reset(session_id)
