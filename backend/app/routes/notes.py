from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Document, Highlight, Note, User
from ..security import current_user, owned

router = APIRouter(prefix="/api", tags=["notes"])


class NoteBody(BaseModel):
    body: str = Field(min_length=1, max_length=20000)
    highlight_id: int | None = None


def public(n: Note) -> dict:
    return {"id": n.id, "body": n.body, "highlight_id": n.highlight_id, "updated_at": n.updated_at.isoformat() + "Z"}


@router.get("/documents/{document_id}/notes")
def list_notes(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Document, document_id, user)
    return [public(n) for n in db.scalars(select(Note).where(Note.document_id == document_id).order_by(Note.id.desc()))]


@router.post("/documents/{document_id}/notes", status_code=201)
def create_note(document_id: int, body: NoteBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Document, document_id, user)
    highlight_id = None
    if body.highlight_id is not None:
        highlight = owned(db, Highlight, body.highlight_id, user)
        highlight_id = highlight.id if highlight.document_id == document_id else None
    note = Note(user_id=user.id, document_id=document_id, highlight_id=highlight_id, body=body.body)
    db.add(note)
    db.commit()
    return public(note)


@router.put("/notes/{note_id}")
def update_note(note_id: int, body: NoteBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    note = owned(db, Note, note_id, user)
    note.body = body.body
    db.commit()
    return public(note)


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, Note, note_id, user))
    db.commit()
