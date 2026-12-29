"""Format detection and text extraction into (page, kind, level, text) blocks."""

import io
import re
import statistics
import zipfile
from dataclasses import dataclass

import docx
import pdfplumber

MAX_UNZIPPED = 300 * 1024 * 1024
MAX_BLOCK_CHARS = 2000
MIN_PAGE_CHARS = 25  # a page with a picture and less text than this is treated as a scan
IMAGE_FORMATS = ("png", "jpg", "tiff", "webp")
ZIP_MARKERS = {
    "word/document.xml": "docx",
    "ppt/presentation.xml": "pptx",
    "xl/workbook.xml": "xlsx",
    "META-INF/container.xml": "epub",
}


class UnsupportedDocument(ValueError):
    pass


@dataclass
class ParsedBlock:
    page: int
    kind: str
    level: int
    text: str


def detect_format(data: bytes, filename: str) -> str:
    """Decide from content; the extension only separates text from other text-like files."""
    if data[:1024].lstrip().startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = set(z.namelist())
                fmt = next((fmt for part, fmt in ZIP_MARKERS.items() if part in names), None)
                if fmt is None:
                    raise UnsupportedDocument("This archive is not a supported document.")
                if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                    raise UnsupportedDocument("This document expands to an unsafe size.")
        except zipfile.BadZipFile:
            raise UnsupportedDocument("This file is damaged and cannot be opened.")
        return fmt
    if data.startswith(b"\xd0\xcf\x11\xe0"):
        raise UnsupportedDocument("Old-style or password-protected Office files are not supported. Save as .docx.")
    from .formats import TEXT_EXTENSIONS  # formats.py builds on this module

    extension = filename.lower().rpartition(".")[2]
    if extension in TEXT_EXTENSIONS and b"\x00" not in data[:4096]:
        return TEXT_EXTENSIONS[extension]
    raise UnsupportedDocument(
        "This file type is not supported. Use PDF, Word, PowerPoint, Excel, EPUB, text, code or an image."
    )


def _split_long(text: str):
    while len(text) > MAX_BLOCK_CHARS:
        cut = max(text.rfind(". ", 0, MAX_BLOCK_CHARS), text.rfind(" ", 0, MAX_BLOCK_CHARS))
        cut = cut + 1 if cut > 0 else MAX_BLOCK_CHARS
        yield text[:cut].strip()
        text = text[cut:].strip()
    if text:
        yield text


def _join_lines(lines: list[str]) -> str:
    out = ""
    for line in lines:
        if out.endswith("-") and line[:1].islower():
            out = out[:-1] + line
        else:
            out = f"{out} {line}" if out else line
    return out


def parse_pdf(data: bytes, max_pages: int, scanned: list[int] | None = None) -> tuple[list[ParsedBlock], int]:
    """`scanned`, when given, collects the numbers of pages that need OCR."""
    try:
        pdf = pdfplumber.open(io.BytesIO(data))
        pages = len(pdf.pages)
    except Exception as exc:  # pdfminer raises many unrelated types
        raise UnsupportedDocument("This PDF is encrypted or damaged and cannot be opened.") from exc
    if pages > max_pages:
        raise UnsupportedDocument(f"This PDF has {pages} pages; the limit is {max_pages}.")
    blocks: list[ParsedBlock] = []
    with pdf:
        for number, page in enumerate(pdf.pages, 1):
            lines = page.extract_text_lines(return_chars=True)
            if scanned is not None and page.images and sum(len(ln["text"]) for ln in lines) < MIN_PAGE_CHARS:
                scanned.append(number)
            if lines:
                sizes = [statistics.median(c["size"] for c in ln["chars"]) for ln in lines]
                body = statistics.median(c["size"] for ln in lines for c in ln["chars"])
                gaps = sorted(max(b["top"] - a["bottom"], 0) for a, b in zip(lines, lines[1:]))
                leading = gaps[len(gaps) // 4] if gaps else 0  # spacing between lines of one paragraph
                group: list[str] = []
                group_heading, prev = False, None
                for ln, size in zip(lines, sizes):
                    heading = size > body * 1.15 and len(ln["text"]) < 150
                    gap = prev is not None and ln["top"] - prev["bottom"] > min(leading + size * 0.3, size * 0.8)
                    if group and (gap or heading != group_heading):
                        blocks.extend(_blocks(number, group_heading, _join_lines(group)))
                        group = []
                    group.append(ln["text"].strip())
                    group_heading, prev = heading, ln
                blocks.extend(_blocks(number, group_heading, _join_lines(group)))
            page.close()  # release cached layout on large files
    return blocks, pages


def _blocks(page: int, heading: bool, text: str):
    for part in _split_long(text.strip()):
        yield ParsedBlock(page, "heading" if heading else "paragraph", 1 if heading else 0, part)


def parse_docx(data: bytes) -> list[ParsedBlock]:
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise UnsupportedDocument("This Word document is damaged and cannot be opened.") from exc
    blocks: list[ParsedBlock] = []
    for item in document.iter_inner_content():  # paragraphs and tables in order
        if isinstance(item, docx.table.Table):
            rows = [" | ".join(c.text.strip() for c in row.cells) for row in item.rows]
            blocks.extend(_blocks(1, False, "\n".join(rows)))
            continue
        style = item.style.name if item.style is not None else ""
        match = re.match(r"Heading (\d)", style)
        for part in _split_long(item.text.strip()):
            if match or style == "Title":
                blocks.append(ParsedBlock(1, "heading", int(match.group(1)) if match else 1, part))
            else:
                blocks.append(ParsedBlock(1, "paragraph", 0, part))
    return blocks


def decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def parse_txt(data: bytes) -> list[ParsedBlock]:
    return [b for para in re.split(r"\r?\n\s*\r?\n", decode(data)) for b in _blocks(1, False, para.strip())]


def parse(data: bytes, fmt: str, max_pages: int) -> tuple[list[ParsedBlock], int]:
    """Formats that carry their own text. PDFs and images go through routes/documents.py."""
    from .formats import ARCHIVES, TEXTS, parse_archive

    if fmt in ARCHIVES:
        return parse_archive(data, fmt)
    reader = TEXTS.get(fmt) or (parse_docx if fmt == "docx" else parse_txt)
    return reader(data), 1
