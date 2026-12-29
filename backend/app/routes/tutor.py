import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import tutor
from ..ai.providers import AIError, get_provider
from ..db import get_db, session_factory
from ..models import Block, Document, Highlight, Message, User
from ..retrieval import context_for, squash
from ..security import current_user, owned, rate_limit

router = APIRouter(prefix="/api", tags=["tutor"])
AI_LIMIT = 20  # AI requests per user per minute
HISTORY = 6


class Rect(BaseModel):
    page: int = Field(ge=1)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(ge=0, le=1)
    h: float = Field(ge=0, le=1)


class NewHighlight(BaseModel):
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=4000)
    block_idx: int | None = Field(None, ge=0)
    start: int | None = Field(None, ge=0)
    end: int | None = Field(None, ge=0)
    rects: list[Rect] = Field(default_factory=list, max_length=200)


class Ask(BaseModel):
    mode: str = "standard"
    question: str | None = Field(None, max_length=1000)
    language: str = Field("English", max_length=30, pattern=r"^[A-Za-z ]+$")
    regenerate: bool = False


class DiagramRequest(BaseModel):
    language: str = Field("English", max_length=30, pattern=r"^[A-Za-z ]+$")


def public(h: Highlight) -> dict:
    return {
        "id": h.id,
        "page": h.page,
        "block_idx": h.block_idx,
        "start": h.start,
        "end": h.end,
        "quote": h.quote,
        "rects": h.rects,
        "difficult": h.difficult,
    }


def public_message(m: Message) -> dict:
    return {
        "id": m.id,
        "role": m.role,
        "kind": m.kind,
        "content": m.content,
        "citations": m.citations,
        "model": m.model,
    }


@router.get("/documents/{document_id}/highlights")
def list_highlights(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Document, document_id, user)
    rows = db.scalars(select(Highlight).where(Highlight.document_id == document_id).order_by(Highlight.id))
    return [public(h) for h in rows]


@router.post("/documents/{document_id}/highlights", status_code=201)
def create_highlight(
    document_id: int, body: NewHighlight, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    doc = owned(db, Document, document_id, user)
    if body.page > max(doc.page_count, 1):
        raise HTTPException(422, "That page does not exist.")
    if body.block_idx is not None:
        block = db.scalar(select(Block).where(Block.document_id == doc.id, Block.idx == body.block_idx))
        piece = squash(block.text[body.start or 0 : body.end]) if block else ""
        if block:
            body.page = block.page  # reflowed views do not know the slide, sheet or chapter
        if not piece or not squash(body.quote).startswith(piece[:40]):
            raise HTTPException(422, "The selection does not match the document.")
    same = select(Highlight).where(
        Highlight.document_id == doc.id,
        Highlight.page == body.page,
        Highlight.quote == body.quote,
        Highlight.block_idx.is_(body.block_idx) if body.block_idx is None else Highlight.block_idx == body.block_idx,
        Highlight.start.is_(body.start) if body.start is None else Highlight.start == body.start,
    )
    if existing := db.scalar(same):
        return public(existing)
    highlight = Highlight(user_id=user.id, document_id=doc.id, **body.model_dump())
    db.add(highlight)
    db.commit()
    return public(highlight)


class HighlightPatch(BaseModel):
    difficult: bool


@router.patch("/highlights/{highlight_id}")
def update_highlight(
    highlight_id: int, body: HighlightPatch, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    highlight = owned(db, Highlight, highlight_id, user)
    highlight.difficult = body.difficult
    db.commit()
    return public(highlight)


@router.delete("/highlights/{highlight_id}", status_code=204)
def delete_highlight(highlight_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, Highlight, highlight_id, user))
    db.commit()


def thread(db: Session, highlight_id: int) -> list[Message]:
    return list(db.scalars(select(Message).where(Message.highlight_id == highlight_id).order_by(Message.id)))


@router.get("/highlights/{highlight_id}/messages")
def list_messages(highlight_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Highlight, highlight_id, user)
    return [public_message(m) for m in thread(db, highlight_id)]


def sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/highlights/{highlight_id}/ask")
def ask(highlight_id: int, body: Ask, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Explain the selection, or answer a follow-up question. Streams server-sent events."""
    highlight = owned(db, Highlight, highlight_id, user)
    question = (body.question or "").strip()
    if not question and body.mode not in tutor.MODES:
        raise HTTPException(422, "Unknown explanation mode.")
    kind = "question" if question else body.mode
    history = thread(db, highlight.id)
    provider = get_provider_or_503()

    cache_key = None
    if not question:
        material = [tutor.PROMPT_VERSION, provider.model, body.mode, body.language, highlight.quote]
        cache_key = hashlib.sha256(json.dumps(material).encode()).hexdigest()
        cached = next((m for m in reversed(history) if m.cache_key == cache_key), None)
        if cached and not body.regenerate:
            return StreamingResponse(iter([sse("done", public_message(cached))]), media_type="text/event-stream")

    rate_limit(f"ai:{user.id}", AI_LIMIT)
    blocks = context_for(db, highlight, question)
    if not blocks:
        raise HTTPException(409, "There is no readable text around this selection.")
    available = tutor.sources(blocks)
    messages = [tutor.system(body.language)]
    if question:
        messages.append(tutor.selection_prompt(highlight.quote, blocks, "Help the reader understand this selection."))
        messages += [{"role": m.role, "content": m.content} for m in history[-HISTORY:] if m.kind != "diagram"]
        messages.append(
            {
                "role": "user",
                "content": f"{question}\n\nIf the earlier explanation did not work, find the likely gap and "
                "teach it a different way.",
            }
        )
    else:
        messages.append(tutor.selection_prompt(highlight.quote, blocks, tutor.MODES[body.mode]))
    request_text = question or body.mode

    def stream():
        parts: list[str] = []
        try:
            for delta in provider.stream(messages):
                parts.append(delta)
                if delta:
                    yield sse("delta", {"text": delta})
        except AIError as exc:
            yield sse("error", {"message": str(exc)})
            return
        content, cited = tutor.check_citations("".join(parts), available)
        if not content:
            yield sse("error", {"message": "The AI model returned nothing. Try again."})
            return
        with session_factory()() as session:
            session.add(Message(highlight_id=highlight_id, role="user", kind=kind, content=request_text))
            answer = Message(
                highlight_id=highlight_id,
                role="assistant",
                kind=kind,
                content=content,
                citations=cited,
                model=provider.model,
                cache_key=cache_key,
            )
            session.add(answer)
            session.commit()
            yield sse("done", public_message(answer))

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


def get_provider_or_503():
    try:
        return get_provider()
    except AIError as exc:
        raise HTTPException(503, str(exc))


@router.post("/highlights/{highlight_id}/diagram", status_code=201)
def diagram(
    highlight_id: int, body: DiagramRequest, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    highlight = owned(db, Highlight, highlight_id, user)
    rate_limit(f"ai:{user.id}", AI_LIMIT)
    provider = get_provider_or_503()
    blocks = context_for(db, highlight)
    if not blocks:
        raise HTTPException(409, "There is no readable text around this selection.")
    try:
        reply = tutor.make_diagram(provider, highlight.quote, blocks, body.language)
    except AIError as exc:
        raise HTTPException(503, str(exc))
    content = f"{reply.caption}\n\n```mermaid\n{reply.diagram}\n```"
    message = Message(
        highlight_id=highlight.id,
        role="assistant",
        kind="diagram",
        content=content,
        citations=tutor.sources(blocks[:1]),
        model=provider.model,
    )
    db.add(message)
    db.commit()
    return public_message(message)


@router.get("/ai/status")
def ai_status(user: User = Depends(current_user)):
    try:
        provider = get_provider()
    except AIError as exc:
        return {"ready": False, "problem": str(exc), "model": None, "local": False}
    problem = provider.status()
    return {"ready": problem is None, "problem": problem, "model": provider.model, "local": provider.local}
