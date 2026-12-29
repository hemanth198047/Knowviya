import io

import pdfplumber
import pypdfium2 as pdfium
import pytest

from app import ocr
from app.config import get_settings

from . import samples

needs_tesseract = pytest.mark.skipif(ocr.command() is None, reason="Tesseract is not installed")


def upload(client, data: bytes, name: str) -> dict:
    response = client.post("/api/documents", files={"file": (name, data)})
    assert response.status_code == 201, response.text
    return client.get(f"/api/documents/{response.json()['id']}").json()


def page_text(client, doc) -> list[str]:
    data = client.get(f"/api/documents/{doc['id']}/file").content
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


def blocks(client, doc):
    return client.get(f"/api/documents/{doc['id']}/blocks").json()


@needs_tesseract
def test_scanned_pdf_becomes_selectable_and_original_is_kept(client, tmp_path):
    scan = samples.scanned_pdf()
    doc = upload(client, scan, "Scan.pdf")
    assert (doc["status"], doc["page_count"], doc["error"]) == ("ready", 2, None)
    found = blocks(client, doc)
    assert any("Chlorophyll is the pigment" in b["text"] and b["page"] == 1 for b in found)
    assert any("enzymes" in b["text"] and b["page"] == 2 for b in found)
    assert any(b["kind"] == "heading" and "plants make food" in b["text"] for b in found)
    assert "Chlorophyll" in page_text(client, doc)[0]

    originals = [p for p in (tmp_path / "files").rglob("*.pdf") if not p.name.endswith(".ocr.pdf")]
    assert [p.read_bytes() for p in originals] == [scan]
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert not list((tmp_path / "files").rglob("*.pdf"))


@needs_tesseract
def test_only_scanned_pages_are_rebuilt(client):
    mixed, typed = pdfium.PdfDocument.new(), pdfium.PdfDocument(samples.pdf())
    mixed.import_pages(typed, [0])
    mixed.import_pages(pdfium.PdfDocument(samples.scanned_pdf()), [1])
    out = io.BytesIO()
    mixed.save(out)
    doc = upload(client, out.getvalue(), "Mixed.pdf")
    text = page_text(client, doc)
    assert "Chlorophyll" in text[0] and "enzymes" in text[1]
    assert {b["page"] for b in blocks(client, doc)} == {1, 2}


@needs_tesseract
@pytest.mark.parametrize("kind,fmt", [("PNG", "png"), ("JPEG", "jpg"), ("TIFF", "tiff"), ("WEBP", "webp")])
def test_photos_of_pages(client, kind, fmt):
    doc = upload(client, samples.page_image(kind), f"page.{fmt}")
    assert (doc["status"], doc["format"], doc["page_count"]) == ("ready", fmt, 1)
    found = blocks(client, doc)
    assert any("Chlorophyll" in b["text"] for b in found)
    assert [b["text"] for b in found if b["kind"] == "heading"] == ["How plants make food"]
    assert "Chlorophyll" in page_text(client, doc)[0]


def test_damaged_image_fails_cleanly(client):
    if ocr.command() is None:
        pytest.skip("Tesseract is not installed")
    doc = upload(client, b"\x89PNG\r\n\x1a\nnot really", "bad.png")
    assert (doc["status"], doc["error"]) == ("failed", "This image is damaged and cannot be opened.")


@needs_tesseract
def test_without_tesseract_then_retry_after_installing(client, monkeypatch):
    monkeypatch.setenv("KNOWVIYA_TESSERACT_CMD", "no-such-program")
    get_settings.cache_clear()
    refused = client.post("/api/documents", files={"file": ("p.png", samples.page_image("PNG"))})
    assert refused.status_code == 415 and "Tesseract" in refused.json()["detail"]
    scan = samples.scanned_pdf()
    doc = upload(client, scan, "Scan.pdf")
    assert doc["status"] == "ready" and "install Tesseract" in doc["error"] and blocks(client, doc) == []

    monkeypatch.delenv("KNOWVIYA_TESSERACT_CMD")
    get_settings.cache_clear()
    upload(client, scan, "Scan.pdf")  # same file again
    assert client.get(f"/api/documents/{doc['id']}").json()["error"] is None
    assert blocks(client, doc)
