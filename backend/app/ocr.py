"""Reads scanned pages and images with the optional Tesseract program.

Each page read this way is rebuilt as "picture plus invisible text", so the PDF viewer can select it.
The uploaded file is never changed.
"""

import csv
import io
import logging
import os
import shutil
import statistics
import subprocess
import tempfile
import threading
from collections import defaultdict
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps, ImageSequence

from .config import get_settings
from .parsing import ParsedBlock, UnsupportedDocument, _blocks, _join_lines

log = logging.getLogger("knowviya.ocr")

DPI = 300
MAX_SIDE = 3600  # longest rendered side in pixels
MAX_IMAGE_PIXELS = 40_000_000
PAGE_TIMEOUT = 120
MIN_CONFIDENCE = 30  # paragraphs below this are usually pictures misread as letters
WINDOWS_DEFAULT = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
# pdfium is not thread-safe, and one OCR job at a time keeps the machine usable
_lock = threading.Lock()


@dataclass
class Result:
    pdf: bytes
    blocks: list[ParsedBlock]
    pages: int


def command() -> str | None:
    found = shutil.which(get_settings().tesseract_cmd)
    if not found and get_settings().tesseract_cmd == "tesseract" and WINDOWS_DEFAULT.is_file():
        found = str(WINDOWS_DEFAULT)
    return found


def read_page(image: Image.Image, page: int, dpi: int) -> tuple[bytes, list[ParsedBlock]]:
    """One page image -> (single-page searchable PDF, text blocks)."""
    with tempfile.TemporaryDirectory() as tmp:
        source, out = Path(tmp) / "page.jpg", Path(tmp) / "out"
        image.save(source, "JPEG", quality=85, dpi=(dpi, dpi))
        subprocess.run(
            [command(), str(source), str(out), "--dpi", str(dpi), "-l", get_settings().ocr_languages, "pdf", "tsv"],
            check=True,
            capture_output=True,
            timeout=PAGE_TIMEOUT,
            env={**os.environ, "OMP_THREAD_LIMIT": "2"},
        )
        return out.with_suffix(".pdf").read_bytes(), blocks_from_tsv(out.with_suffix(".tsv").read_text("utf-8"), page)


def blocks_from_tsv(tsv: str, page: int) -> list[ParsedBlock]:
    paragraphs: dict[tuple, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    heights: dict[tuple, dict[str, int]] = defaultdict(dict)
    confidence: dict[tuple, list[float]] = defaultdict(list)
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        key = (row["block_num"], row["par_num"])
        if row["level"] == "4":
            heights[key][row["line_num"]] = int(row["height"])
        elif row["level"] == "5" and (text := (row["text"] or "").strip()):
            paragraphs[key][row["line_num"]].append(text)
            confidence[key].append(float(row["conf"]))
    keys = [k for k in paragraphs if statistics.mean(confidence[k]) >= MIN_CONFIDENCE]
    if not keys:
        return []
    body = statistics.median(h for k in keys for h in heights[k].values())
    blocks = []
    for key in keys:
        # Tesseract often joins a heading to the paragraph below it, so split where the letters change size
        runs = groupby(paragraphs[key].items(), key=lambda line: heights[key][line[0]] > body * 1.35)
        for large, lines in runs:
            text = _join_lines([" ".join(words) for _, words in lines])
            blocks.extend(_blocks(page, large and len(text) < 150, text))
    return blocks


def read_pdf(data: bytes, scanned: list[int], known: list[ParsedBlock]) -> Result:
    """OCR the given 1-based pages; keep every other page and its text as it is."""
    todo = set(scanned[: get_settings().max_ocr_pages])
    with _lock:
        source, output = pdfium.PdfDocument(data), pdfium.PdfDocument.new()
        blocks = [b for b in known if b.page not in todo]
        for number in range(1, len(source) + 1):
            if number not in todo:
                output.import_pages(source, [number - 1])
                continue
            page = source[number - 1]
            scale = min(DPI / 72, MAX_SIDE / max(page.get_size()))
            image = page.render(scale=scale).to_pil().convert("RGB")
            single, found = read_page(image, number, round(scale * 72))
            output.import_pages(pdfium.PdfDocument(single))
            blocks.extend(found)
        out = io.BytesIO()
        output.save(out)
        return Result(out.getvalue(), sorted(blocks, key=lambda b: b.page), len(source))


def read_image(data: bytes) -> Result:
    try:
        picture = Image.open(io.BytesIO(data))
        if picture.width * picture.height > MAX_IMAGE_PIXELS:
            raise UnsupportedDocument("This image is too large. Use one under 40 megapixels.")
        frames = []
        for frame in ImageSequence.Iterator(picture):
            upright = ImageOps.exif_transpose(frame).convert("RGBA")
            flat = Image.new("RGB", upright.size, "white")
            flat.paste(upright, mask=upright.getchannel("A"))
            flat.thumbnail((MAX_SIDE, MAX_SIDE))
            frames.append(flat)
            if len(frames) >= get_settings().max_ocr_pages:
                break
    except UnsupportedDocument:
        raise
    except Exception as exc:  # Pillow raises many unrelated types
        raise UnsupportedDocument("This image is damaged and cannot be opened.") from exc
    with _lock:
        output, blocks = pdfium.PdfDocument.new(), []
        for number, image in enumerate(frames, 1):
            dpi = min(600, max(70, round(image.width / 8.27)))  # show the page about A4 wide
            single, found = read_page(image, number, dpi)
            output.import_pages(pdfium.PdfDocument(single))
            blocks.extend(found)
        out = io.BytesIO()
        output.save(out)
    return Result(out.getvalue(), blocks, len(frames))
