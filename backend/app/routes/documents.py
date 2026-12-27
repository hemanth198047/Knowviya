import hashlib
import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db, session_factory
from ..models import Block, Document, User
from ..parsing import UnsupportedDocument, detect_format, parse
from ..retrieval import document_blocks
from ..security import current_user, owned

router = APIRouter(prefix="/api/documents", tags=["documents"])
log = logging.getLogger("knowviya.documents")


def file_path(doc: Document) -> Path:
    # built only from server-side values, never from the uploaded name
    return get_settings().data_dir / "files" / str(doc.user_id) / f"{doc.sha256}.{doc.format}"


def process(document_id: int) -> None:
    with session_factory()() as db:
        doc = db.get(Document, document_id)
        if doc is None:
            return
        try:
            blocks, pages = parse(file_path(doc).read_bytes(), doc.format, get_settings().max_pdf_pages)
            db.execute(delete(Block).where(Block.document_id == doc.id))
            db.add_all(
                Block(document_id=doc.id, idx=i, page=b.page, kind=b.kind, level=b.level, text=b.text)
                for i, b in enumerate(blocks)
            )
            doc.page_count, doc.status = pages, "ready"
            doc.error = None if blocks else (
                "No selectable text was found (probably a scan). Reading works; highlighting needs OCR, "
                "which is not supported yet."
            )
        except UnsupportedDocument as exc:
            doc.status, doc.error = "failed", str(exc)
        except Exception:
            log.exception("Processing failed for document %s", doc.id)
            doc.status, doc.error = "failed", "This document could not be processed."
        db.commit()


def public(doc: Document) -> dict:
    return {
        "id": doc.id,
        "title": doc.title,
        "format": doc.format,
        "size": doc.size,
        "status": doc.status,
        "error": doc.error,
        "page_count": doc.page_count,
        "last_page": doc.last_page,
        "concepts_read_to": doc.concepts_read_to,
        "created_at": doc.created_at.isoformat() + "Z",
    }


@router.get("")
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc()))
    return [public(d) for d in rows]


@router.post("", status_code=201)
def upload(
    file: UploadFile, tasks: BackgroundTasks, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Files must be {get_settings().max_upload_mb} MB or smaller.")
    if not data:
        raise HTTPException(400, "This file is empty.")
    name = Path(file.filename or "document").name[:300]
    try:
        fmt = detect_format(data, name)
    except UnsupportedDocument as exc:
        raise HTTPException(415, str(exc))
    digest = hashlib.sha256(data).hexdigest()
    existing = select(Document).where(Document.user_id == user.id, Document.sha256 == digest)
    if doc := db.scalar(existing):
        return public(doc) | {"duplicate": True}
    doc = Document(
        user_id=user.id, title=Path(name).stem, filename=name, format=fmt, sha256=digest, size=len(data)
    )
    path = file_path(doc)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    db.add(doc)
    try:
        db.commit()
    except IntegrityError:  # same file uploaded twice at once
        db.rollback()
        return public(db.scalar(existing)) | {"duplicate": True}
    tasks.add_task(process, doc.id)
    return public(doc)


@router.get("/{document_id}")
def get_document(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return public(owned(db, Document, document_id, user))


@router.get("/{document_id}/blocks")
def get_blocks(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Document, document_id, user)
    return [
        {"idx": b.idx, "page": b.page, "kind": b.kind, "level": b.level, "text": b.text}
        for b in document_blocks(db, document_id)
    ]


@router.get("/{document_id}/file")
def get_file(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned(db, Document, document_id, user)
    media = "application/pdf" if doc.format == "pdf" else "application/octet-stream"
    return FileResponse(file_path(doc), media_type=media, filename=doc.filename, content_disposition_type="attachment")


class Progress(BaseModel):
    last_page: int = Field(ge=1)


@router.patch("/{document_id}", status_code=204)
def save_progress(
    document_id: int, body: Progress, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    doc = owned(db, Document, document_id, user)
    doc.last_page = min(body.last_page, max(doc.page_count, 1))
    db.commit()


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned(db, Document, document_id, user)
    path = file_path(doc)
    db.delete(doc)  # blocks, highlights, messages, quizzes and notes cascade
    db.commit()
    path.unlink(missing_ok=True)
