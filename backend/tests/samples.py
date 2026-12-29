"""Original sample documents generated for tests (no third-party text)."""

import io
import zipfile

import docx
import pypdfium2 as pdfium
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

PAGES = [
    (
        "How plants make food",
        [
            "Photosynthesis is the process by which green plants turn light energy into chemical energy. "
            "It takes place mainly in the chloroplasts of leaf cells.",
            "Chlorophyll is the pigment that absorbs light. It absorbs red and blue light strongly and "
            "reflects much of the green light, which is why leaves look green.",
            "The inputs are carbon dioxide, which enters through small pores called stomata, and water, "
            "which is drawn up from the roots. The outputs are glucose and oxygen.",
        ],
    ),
    (
        "What limits the rate",
        [
            "The rate of photosynthesis depends on light intensity, carbon dioxide concentration and "
            "temperature. Whichever is in shortest supply limits the rate.",
            "Above a certain temperature the enzymes involved begin to lose their shape, so the rate falls.",
        ],
    ),
]


def pdf() -> bytes:
    out, styles = io.BytesIO(), getSampleStyleSheet()
    story = []
    for heading, paragraphs in PAGES:
        story.append(Paragraph(heading, styles["Heading1"]))
        story += [Paragraph(p, styles["BodyText"]) for p in paragraphs]
        story.append(PageBreak())
    SimpleDocTemplate(out, pagesize=A4).build(story[:-1])
    return out.getvalue()


def word() -> bytes:
    document, out = docx.Document(), io.BytesIO()
    for heading, paragraphs in PAGES:
        document.add_heading(heading, level=1)
        for p in paragraphs:
            document.add_paragraph(p)
    document.add_table(rows=1, cols=2).rows[0].cells[0].text = "Input"
    document.save(out)
    return out.getvalue()


def text() -> bytes:
    return "\n\n".join(p for _, paragraphs in PAGES for p in paragraphs).encode()


def _page_pictures():
    return [page.render(scale=200 / 72).to_pil().convert("RGB") for page in pdfium.PdfDocument(pdf())]


def scanned_pdf() -> bytes:
    """The sample pages as pictures only, like a scanner produces."""
    first, *rest = _page_pictures()
    out = io.BytesIO()
    first.save(out, "PDF", save_all=True, append_images=rest, resolution=200)
    return out.getvalue()


def page_image(kind: str) -> bytes:
    out = io.BytesIO()
    _page_pictures()[0].save(out, kind)
    return out.getvalue()


def _zipped(parts: dict[str, str]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, body in parts.items():
            z.writestr(name, body)
    return out.getvalue()


_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def _rels(target: str) -> str:
    return f'<Relationships><Relationship Id="rId1" Target="{target}"/></Relationships>'


def slides() -> bytes:
    def shape(text: str, placeholder: str) -> str:
        return (
            f'<p:sp><p:nvSpPr><p:nvPr><p:ph type="{placeholder}"/></p:nvPr></p:nvSpPr>'
            f"<p:txBody><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>"
        )

    heading, paragraphs = PAGES[0]
    return _zipped({
        "ppt/presentation.xml": f'<p:presentation xmlns:p="{_P}" xmlns:r="{_R}">'
        '<p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>',
        "ppt/_rels/presentation.xml.rels": _rels("slides/slide1.xml"),
        "ppt/slides/slide1.xml": f'<p:sld xmlns:p="{_P}" xmlns:a="{_A}"><p:cSld><p:spTree>'
        + shape(heading, "title") + shape(paragraphs[1], "body") + "</p:spTree></p:cSld></p:sld>",
    })


def spreadsheet() -> bytes:
    return _zipped({
        "xl/workbook.xml": f'<workbook xmlns:r="{_R}"><sheets><sheet name="Rates" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": _rels("worksheets/sheet1.xml"),
        "xl/sharedStrings.xml": "<sst><si><t>Light</t></si><si><t>Oxygen</t></si></sst>",
        "xl/worksheets/sheet1.xml": '<worksheet><sheetData><row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row>'
        '<row><c><v>10</v></c><c t="inlineStr"><is><t>low</t></is></c></row></sheetData></worksheet>',
    })


def ebook(protected: bool = False) -> bytes:
    heading, paragraphs = PAGES[0]
    parts = {
        "mimetype": "application/epub+zip",
        "META-INF/container.xml": '<container><rootfiles><rootfile full-path="OEBPS/book.opf"/></rootfiles></container>',
        "OEBPS/book.opf": '<package><manifest><item id="c1" href="one.xhtml"/></manifest>'
        '<spine><itemref idref="c1"/></spine></package>',
        "OEBPS/one.xhtml": f"<html><head><title>x</title></head><body><h1>{heading}</h1>"
        f"<p>{paragraphs[1]}</p><script>alert(1)</script></body></html>",
    }
    if protected:
        parts["META-INF/encryption.xml"] = '<encryption><CipherReference URI="OEBPS/one.xhtml"/></encryption>'
    return _zipped(parts)
