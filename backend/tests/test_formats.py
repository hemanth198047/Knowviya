import pytest

from . import samples


def upload(client, name: str, data: bytes) -> tuple[dict, list[dict]]:
    response = client.post("/api/documents", files={"file": (name, data)})
    assert response.status_code == 201, response.text
    doc = client.get(f"/api/documents/{response.json()['id']}").json()
    return doc, client.get(f"/api/documents/{doc['id']}/blocks").json()


@pytest.mark.parametrize(
    "name,data,fmt,heading,body",
    [
        ("Deck.pptx", samples.slides(), "pptx", "Slide 1: How plants make food", "Chlorophyll is the pigment"),
        ("Rates.xlsx", samples.spreadsheet(), "xlsx", "Rates", "Light | Oxygen\n10 | low"),
        ("Book.epub", samples.ebook(), "epub", "How plants make food", "Chlorophyll is the pigment"),
        ("notes.md", b"# Plants\n\nSee **chlorophyll** [here](http://x).\n", "md", "Plants", "See chlorophyll here."),
        ("page.html", b"<h1>Plants</h1><p>Leaves are <b>green</b>.</p>", "html", "Plants", "Leaves are green."),
        ("rates.csv", b"light,oxygen\n10,low\n", "csv", None, "light | oxygen\n10 | low"),
        ("f.py", b"def f(x):\n    return x\n", "code", None, "def f(x):\n    return x"),
    ],
)
def test_format(client, name, data, fmt, heading, body):
    doc, blocks = upload(client, name, data)
    assert (doc["format"], doc["status"], doc["error"]) == (fmt, "ready", None)
    assert [b["text"] for b in blocks if b["kind"] == "heading"] == ([heading] if heading else [])
    text = next(b for b in blocks if b["kind"] != "heading")
    assert text["text"].startswith(body)
    assert "alert(1)" not in str(blocks)

    picked = {"page": 1, "quote": text["text"][:5], "block_idx": text["idx"], "start": 0, "end": 5, "rects": []}
    saved = client.post(f"/api/documents/{doc['id']}/highlights", json=picked)
    assert saved.status_code == 201, saved.text


@pytest.mark.parametrize(
    "name,data,message",
    [
        ("locked.epub", samples.ebook(protected=True), "copy-protected"),
        ("broken.pptx", samples._zipped({"ppt/presentation.xml": "<oops"}), "damaged"),
    ],
)
def test_unreadable_archives_fail_cleanly(client, name, data, message):
    doc, blocks = upload(client, name, data)
    assert doc["status"] == "failed" and message in doc["error"] and blocks == []


def test_unknown_types_are_refused(client):
    for name, data in [("a.zip", samples._zipped({"a.txt": "hi"})), ("a.exe", b"MZ\x00\x00")]:
        assert client.post("/api/documents", files={"file": (name, data)}).status_code == 415
