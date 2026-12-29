"""Readers for formats shown as reflowed text. Files are only read: no macros, scripts or links are run."""

import csv
import io
import posixpath
import re
import zipfile
from html.parser import HTMLParser
from urllib.parse import unquote

from lxml import etree

from .parsing import ParsedBlock, UnsupportedDocument, _blocks, decode

ROWS_PER_BLOCK = 20
MAX_ROWS = 20_000
CODE_BLOCK_CHARS = 1500
CODE_EXTENSIONS = (
    "py js jsx ts tsx java c h cc cpp hpp cs go rs kt swift sh ps1 sql rb php r scala dart lua m "
    "json yaml yml toml ini cfg xml tex css"
).split()
TEXT_EXTENSIONS = {
    "txt": "txt", "text": "txt", "md": "md", "markdown": "md", "csv": "csv", "tsv": "csv",
    "htm": "html", "html": "html", **{ext: "code" for ext in CODE_EXTENSIONS},
}


# -- plain-text family ---------------------------------------------------------------------------

def pieces(text: str, kind: str, page: int = 1):
    """Split on line ends only, so indentation and table rows survive."""
    chunk = ""
    for line in text.split("\n"):
        if chunk and len(chunk) + len(line) > CODE_BLOCK_CHARS:
            yield ParsedBlock(page, kind, 0, chunk.rstrip())
            chunk = ""
        chunk += line[:CODE_BLOCK_CHARS] + "\n"
    if chunk.strip():
        yield ParsedBlock(page, kind, 0, chunk.rstrip())


def parse_code(data: bytes) -> list[ParsedBlock]:
    text = decode(data).replace("\r\n", "\n")
    blocks: list[ParsedBlock] = []
    group = ""
    for part in re.split(r"\n\s*\n", text):  # keep related definitions together
        if group and len(group) + len(part) > CODE_BLOCK_CHARS:
            blocks.extend(pieces(group, "code"))
            group = ""
        group = f"{group}\n\n{part}" if group else part.strip("\n")
    blocks.extend(pieces(group, "code"))
    return blocks


def parse_markdown(data: bytes) -> list[ParsedBlock]:
    blocks: list[ParsedBlock] = []
    paragraph: list[str] = []
    fence: list[str] | None = None

    def flush():
        text = " ".join(paragraph).strip()
        text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links and images -> their label
        text = re.sub(r"(\*\*|__|`)(.+?)\1", r"\2", text)
        blocks.extend(_blocks(1, False, text))
        paragraph.clear()

    for line in decode(data).splitlines():
        if line.lstrip().startswith("```"):
            if fence is None:
                flush()
                fence = []
            else:
                blocks.extend(pieces("\n".join(fence), "code"))
                fence = None
        elif fence is not None:
            fence.append(line)
        elif match := re.match(r"(#{1,6})\s+(.*)", line):
            flush()
            blocks.append(ParsedBlock(1, "heading", len(match[1]), match[2].strip(" #")))
        elif not line.strip():
            flush()
        elif re.match(r"\s*([-*+]|\d+\.)\s|\s*\|", line):  # list items and table rows stand alone
            flush()
            paragraph.append(line.strip())
            flush()
        else:
            paragraph.append(line.strip())
    flush()
    blocks.extend(pieces("\n".join(fence or []), "code"))
    return blocks


def table(rows: list[list[str]], page: int):
    """Rows in groups, each repeating the header so a group makes sense on its own."""
    lines = [" | ".join(row) for row in rows]
    header, body = lines[0], lines[1:]
    for at in range(0, max(len(body), 1), ROWS_PER_BLOCK):
        yield from pieces("\n".join([header, *body[at : at + ROWS_PER_BLOCK]]), "table", page)


def parse_csv(data: bytes) -> list[ParsedBlock]:
    text = decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    try:
        rows = [row for row, _ in zip(csv.reader(io.StringIO(text), dialect), range(MAX_ROWS)) if any(row)]
    except csv.Error as exc:
        raise UnsupportedDocument("This table file could not be read.") from exc
    return list(table(rows, 1)) if rows else []


# -- HTML and EPUB -------------------------------------------------------------------------------

class _Text(HTMLParser):
    SKIP = {"script", "style", "template", "nav", "svg", "noscript", "head"}
    BREAK = {"p", "div", "li", "tr", "br", "section", "article", "blockquote", "table", "ul", "ol", "dt", "dd"}

    def __init__(self, page: int):
        super().__init__()
        self.page, self.blocks, self.text = page, [], []
        self.skip, self.pre, self.heading = 0, False, 0

    def flush(self):
        raw = "".join(self.text)
        self.text.clear()
        if self.pre:
            self.blocks.extend(pieces(raw.strip("\n"), "code", self.page))
        elif text := " ".join(raw.split()):
            if self.heading:
                self.blocks.append(ParsedBlock(self.page, "heading", self.heading, text[:300]))
            else:
                self.blocks.extend(_blocks(self.page, False, text))

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BREAK or tag == "pre" or re.fullmatch(r"h[1-6]", tag):
            self.flush()
            self.pre = self.pre or tag == "pre"
            if tag[0] == "h" and tag[1:].isdigit():
                self.heading = int(tag[1:])
        elif tag in ("td", "th"):
            self.text.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(self.skip - 1, 0)
        elif tag == "pre":
            self.flush()
            self.pre = False
        elif tag in self.BREAK or re.fullmatch(r"h[1-6]", tag):
            self.flush()
            self.heading = 0

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)


def parse_html(data: bytes, page: int = 1) -> list[ParsedBlock]:
    reader = _Text(page)
    reader.feed(decode(data))
    reader.close()
    reader.flush()
    return reader.blocks


# -- zipped XML formats --------------------------------------------------------------------------

def _xml(z: zipfile.ZipFile, name: str):
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    return etree.fromstring(z.read(name), parser)


def _tag(node, name: str):
    return node.iter("{*}" + name)


def _related(z: zipfile.ZipFile, part: str, ids: list[str]) -> list[str]:
    """Zip paths of the parts that `part` links to, in the order of `ids`."""
    folder, name = posixpath.split(part)
    links = {r.get("Id"): r.get("Target") for r in _tag(_xml(z, f"{folder}/_rels/{name}.rels"), "Relationship")}
    return [
        t.lstrip("/") if t.startswith("/") else posixpath.normpath(f"{folder}/{t}") for t in (links[i] for i in ids)
    ]


def _rel_id(node) -> str:
    return next(v for k, v in node.attrib.items() if k.endswith("}id"))


def parse_pptx(z: zipfile.ZipFile) -> tuple[list[ParsedBlock], int]:
    part = "ppt/presentation.xml"
    slides = _related(z, part, [_rel_id(s) for s in _tag(_xml(z, part), "sldId")])
    blocks: list[ParsedBlock] = []
    for number, slide in enumerate(slides, 1):
        root = _xml(z, slide)
        title, body = [], []
        for shape in (n for n in root.iter("{*}sp", "{*}graphicFrame")):
            is_title = any(ph.get("type") in ("title", "ctrTitle") for ph in _tag(shape, "ph"))
            for paragraph in _tag(shape, "p"):
                if not paragraph.tag.endswith("}p") or "drawingml" not in paragraph.tag:
                    continue
                if text := "".join(t.text or "" for t in _tag(paragraph, "t")).strip():
                    (title if is_title else body).append(text)
        heading = f"Slide {number}: {' '.join(title)}" if title else f"Slide {number}"
        blocks.append(ParsedBlock(number, "heading", 1, heading[:300]))
        for text in body:
            blocks.extend(_blocks(number, False, text))
    return blocks, len(slides)


def parse_xlsx(z: zipfile.ZipFile) -> tuple[list[ParsedBlock], int]:
    part = "xl/workbook.xml"
    sheets = list(_tag(_xml(z, part), "sheet"))
    paths = _related(z, part, [_rel_id(s) for s in sheets])
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = ["".join(t.text or "" for t in _tag(si, "t")) for si in _tag(_xml(z, "xl/sharedStrings.xml"), "si")]

    def value(cell) -> str:
        if cell.get("t") == "inlineStr":
            return "".join(t.text or "" for t in _tag(cell, "t"))
        raw = next((v.text or "" for v in _tag(cell, "v")), "")
        return shared[int(raw)] if cell.get("t") == "s" and raw else raw

    blocks: list[ParsedBlock] = []
    for number, (sheet, path) in enumerate(zip(sheets, paths), 1):
        rows = []
        for row in _tag(_xml(z, path), "row"):
            cells = [value(c).strip() for c in _tag(row, "c")]
            if any(cells):
                rows.append(cells)
            if len(rows) >= MAX_ROWS:
                break
        blocks.append(ParsedBlock(number, "heading", 1, sheet.get("name", f"Sheet {number}")[:300]))
        if rows:
            blocks.extend(table(rows, number))
    return blocks, len(sheets)


def parse_epub(z: zipfile.ZipFile) -> tuple[list[ParsedBlock], int]:
    package = next(_tag(_xml(z, "META-INF/container.xml"), "rootfile")).get("full-path")
    root = _xml(z, package)
    items = {i.get("id"): i.get("href") for i in _tag(root, "item")}
    folder = posixpath.dirname(package)
    chapters = [
        posixpath.normpath(posixpath.join(folder, unquote(items[ref.get("idref")])))
        for ref in _tag(root, "itemref")
    ]
    if "META-INF/encryption.xml" in z.namelist():  # also used to scramble fonts, which does not matter here
        locked = {unquote(r.get("URI", "")) for r in _tag(_xml(z, "META-INF/encryption.xml"), "CipherReference")}
        if locked & set(chapters):
            raise UnsupportedDocument("This ebook is copy-protected (DRM) and cannot be opened.")
    blocks: list[ParsedBlock] = []
    for number, chapter in enumerate(chapters, 1):
        blocks.extend(parse_html(z.read(chapter), number))
    return blocks, len(chapters)


ARCHIVES = {"pptx": parse_pptx, "xlsx": parse_xlsx, "epub": parse_epub}
TEXTS = {"md": parse_markdown, "code": parse_code, "csv": parse_csv, "html": parse_html}


def parse_archive(data: bytes, fmt: str) -> tuple[list[ParsedBlock], int]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return ARCHIVES[fmt](z)
    except UnsupportedDocument:
        raise
    except Exception as exc:  # missing parts and bad XML come in many types
        raise UnsupportedDocument("This file is damaged and cannot be opened.") from exc
