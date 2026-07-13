from collections.abc import Generator
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Integer, JSON, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import get_settings
from app.schemas import InteractionDraft


class Base(DeclarativeBase):
    pass


class Interaction(Base):
    __tablename__ = "interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    hcp_name: Mapped[str] = mapped_column(String(255), nullable=True)
    interaction_date: Mapped[date] = mapped_column(Date, nullable=True)
    interaction_type: Mapped[str] = mapped_column(String(120), nullable=True)
    product_discussed: Mapped[str] = mapped_column(String(255), nullable=True)
    sentiment: Mapped[str] = mapped_column(String(40), nullable=True)
    outcome_status: Mapped[str] = mapped_column(String(120), nullable=True)
    materials_shared: Mapped[list[str]] = mapped_column(JSON, default=list)
    samples_provided: Mapped[list[str]] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text, nullable=True)
    attendees: Mapped[list[str]] = mapped_column(JSON, default=list)
    next_steps: Mapped[str] = mapped_column(Text, nullable=True)
    follow_up_date: Mapped[date] = mapped_column(Date, nullable=True)
    follow_up_type: Mapped[str] = mapped_column(String(120), nullable=True)
    follow_up_owner: Mapped[str] = mapped_column(String(120), nullable=True)
    priority: Mapped[str] = mapped_column(String(40), nullable=True)
    consent_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def upsert_interaction(db: Session, draft: InteractionDraft) -> Interaction:
    interaction = None
    if draft.interaction_id:
        interaction = db.get(Interaction, draft.interaction_id)

    if interaction is None:
        interaction = Interaction()
        db.add(interaction)

    interaction.hcp_name = draft.hcp_name
    interaction.interaction_date = parse_date(draft.interaction_date)
    interaction.interaction_type = draft.interaction_type
    interaction.product_discussed = draft.product_discussed
    interaction.sentiment = draft.sentiment
    interaction.outcome_status = draft.outcome_status
    interaction.materials_shared = draft.materials_shared
    interaction.samples_provided = draft.samples_provided
    interaction.summary = draft.summary
    interaction.attendees = draft.attendees
    interaction.next_steps = draft.next_steps
    interaction.follow_up_date = parse_date(draft.follow_up_date)
    interaction.follow_up_type = draft.follow_up_type
    interaction.follow_up_owner = draft.follow_up_owner
    interaction.priority = draft.priority
    interaction.consent_confirmed = draft.consent_confirmed
    interaction.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(interaction)
    return interaction
