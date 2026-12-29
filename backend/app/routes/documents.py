import hashlib
import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import ocr
from ..config import get_settings
from ..db import get_db, session_factory
from ..models import Block, Document, User
from ..parsing import IMAGE_FORMATS, UnsupportedDocument, detect_format, parse, parse_pdf
from ..retrieval import document_blocks
from ..security import current_user, owned

router = APIRouter(prefix="/api/documents", tags=["documents"])
log = logging.getLogger("knowviya.documents")


def file_path(doc: Document) -> Path:
    # built only from server-side values, never from the uploaded name
    return get_settings().data_dir / "files" / str(doc.user_id) / f"{doc.sha256}.{doc.format}"


def readable_path(doc: Document) -> Path:
    """The copy made by OCR, which the viewer shows instead of the upload."""
    return file_path(doc).with_name(f"{doc.sha256}.ocr.pdf")


def extract(doc: Document):
    """-> (blocks, pages, searchable PDF or None, note for the reader or None)"""
    data = file_path(doc).read_bytes()
    limit = get_settings().max_ocr_pages
    if doc.format in IMAGE_FORMATS:
        if not ocr.command():
            raise UnsupportedDocument("Reading images needs Tesseract, which was not found. See the README.")
        try:
            result = ocr.read_image(data)
        except UnsupportedDocument:
            raise
        except Exception as exc:
            log.exception("OCR failed for document %s", doc.id)
            raise UnsupportedDocument("Text recognition failed. Check the Tesseract language settings.") from exc
        note = None if result.blocks else "No text was recognised in this image."
        return result.blocks, result.pages, result.pdf, note
    if doc.format != "pdf":
        blocks, pages = parse(data, doc.format, get_settings().max_pdf_pages)
        return blocks, pages, None, None if blocks else "This document has no text."
    scanned: list[int] = []
    blocks, pages = parse_pdf(data, get_settings().max_pdf_pages, scanned)
    if not scanned:
        return blocks, pages, None, None if blocks else "No selectable text was found in this PDF."
    if not ocr.command():
        return blocks, pages, None, (
            "Some pages are scans. To highlight them, install Tesseract (see the README) "
            "and upload this file again."
        )
    try:
        result = ocr.read_pdf(data, scanned, blocks)
    except Exception:
        log.exception("OCR failed for document %s", doc.id)
        return blocks, pages, None, "Text recognition failed on the scanned pages."
    note = None
    if len(scanned) > limit:
        note = f"Only the first {limit} of {len(scanned)} scanned pages were read."
    elif not result.blocks:
        note = "No text was recognised on the scanned pages."
    return result.blocks, pages, result.pdf, note


def process(document_id: int) -> None:
    with session_factory()() as db:
        doc = db.get(Document, document_id)
        if doc is None:
            return
        try:
            blocks, pages, searchable, note = extract(doc)
            if searchable:
                readable_path(doc).write_bytes(searchable)
            db.execute(delete(Block).where(Block.document_id == doc.id))
            db.add_all(
                Block(document_id=doc.id, idx=i, page=b.page, kind=b.kind, level=b.level, text=b.text)
                for i, b in enumerate(blocks)
            )
            doc.page_count, doc.status, doc.error = pages, "ready", note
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
    if fmt in IMAGE_FORMATS and not ocr.command():
        raise HTTPException(415, "Reading images needs Tesseract, which was not found. See the README.")
    digest = hashlib.sha256(data).hexdigest()
    existing = select(Document).where(Document.user_id == user.id, Document.sha256 == digest)
    if doc := db.scalar(existing):
        # nothing was readable last time (for example before Tesseract was installed): try again
        if doc.status != "processing" and not db.scalar(select(Block.id).where(Block.document_id == doc.id).limit(1)):
            doc.status, doc.error = "processing", None
            db.commit()
            tasks.add_task(process, doc.id)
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
    path, name = file_path(doc), doc.filename
    if readable_path(doc).is_file():
        path, name = readable_path(doc), f"{Path(name).stem}.pdf"
    media = "application/pdf" if path.suffix == ".pdf" else "application/octet-stream"
    return FileResponse(path, media_type=media, filename=name, content_disposition_type="attachment")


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
    paths = file_path(doc), readable_path(doc)
    db.delete(doc)  # blocks, highlights, messages, quizzes and notes cascade
    db.commit()
    for path in paths:
        path.unlink(missing_ok=True)
