"""Original sample documents generated for tests (no third-party text)."""

import io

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
