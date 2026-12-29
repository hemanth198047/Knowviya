from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    # naive UTC: identical behaviour on SQLite and PostgreSQL
    return datetime.now(timezone.utc).replace(tzinfo=None)


def fk(target: str, **kw):
    return mapped_column(ForeignKey(target, ondelete="CASCADE"), index=True, **kw)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("user_id", "sha256"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    title: Mapped[str] = mapped_column(String(300))
    filename: Mapped[str] = mapped_column(String(300))
    format: Mapped[str] = mapped_column(String(10))  # pdf | docx | txt
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default="processing")  # processing | ready | failed
    error: Mapped[str | None] = mapped_column(Text)
    page_count: Mapped[int] = mapped_column(default=0)
    last_page: Mapped[int] = mapped_column(default=1)
    concepts_read_to: Mapped[int] = mapped_column(default=0, server_default="0")  # next block to read
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Block(Base):
    """Normalized text unit. `page` is the PDF page, or 1 for reflowed formats."""

    __tablename__ = "blocks"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = fk("documents.id")
    idx: Mapped[int]
    page: Mapped[int]
    kind: Mapped[str] = mapped_column(String(12))  # heading | paragraph | code | table
    level: Mapped[int] = mapped_column(default=0)
    text: Mapped[str] = mapped_column(Text)


class Highlight(Base):
    """A saved selection; its messages form the tutor conversation about it."""

    __tablename__ = "highlights"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    document_id: Mapped[int] = fk("documents.id")
    page: Mapped[int]
    block_idx: Mapped[int | None]
    start: Mapped[int | None]
    end: Mapped[int | None]
    quote: Mapped[str] = mapped_column(Text)
    rects: Mapped[list] = mapped_column(JSON, default=list)
    difficult: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    highlight_id: Mapped[int] = fk("highlights.id")
    role: Mapped[str] = mapped_column(String(10))  # user | assistant
    kind: Mapped[str] = mapped_column(String(20))  # explanation mode, question or diagram
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    model: Mapped[str | None] = mapped_column(String(100))
    cache_key: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Quiz(Base):
    __tablename__ = "quizzes"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    document_id: Mapped[int] = fk("documents.id")
    highlight_id: Mapped[int | None] = mapped_column(ForeignKey("highlights.id", ondelete="SET NULL"), index=True)
    concept_id: Mapped[int | None] = mapped_column(
        ForeignKey("concepts.id", ondelete="CASCADE", name="fk_quizzes_concept"), index=True
    )
    difficulty: Mapped[str] = mapped_column(String(10), default="recall", server_default="recall")
    questions: Mapped[list] = mapped_column(JSON)  # includes answers; never sent before an attempt
    model: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    quiz_id: Mapped[int] = fk("quizzes.id")
    answers: Mapped[list] = mapped_column(JSON)
    score: Mapped[int]
    total: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Note(Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    document_id: Mapped[int] = fk("documents.id")
    highlight_id: Mapped[int | None] = mapped_column(ForeignKey("highlights.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Concept(Base):
    __tablename__ = "concepts"
    __table_args__ = (UniqueConstraint("document_id", "key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    document_id: Mapped[int] = fk("documents.id")
    name: Mapped[str] = mapped_column(String(120))
    key: Mapped[str] = mapped_column(String(120))  # case-folded name, for de-duplication
    definition: Mapped[str] = mapped_column(Text, default="")
    block_idx: Mapped[int | None]  # None: a prerequisite the document does not explain
    confidence: Mapped[int | None]  # self-reported 1-5; kept apart from mastery


class Prerequisite(Base):
    __tablename__ = "prerequisites"
    concept_id: Mapped[int] = mapped_column(ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True)
    requires_id: Mapped[int] = mapped_column(ForeignKey("concepts.id", ondelete="CASCADE"), primary_key=True)


class Card(Base):
    __tablename__ = "cards"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    document_id: Mapped[int] = fk("documents.id")
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    schedule: Mapped[dict] = mapped_column(JSON)  # FSRS card state
    due: Mapped[datetime] = mapped_column(DateTime, index=True)


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id")
    card_id: Mapped[int] = fk("cards.id")
    rating: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
