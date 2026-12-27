import io
import json
import zipfile

import pytest

from app.parsing import UnsupportedDocument, detect_format

from . import fake_ollama, samples

QUOTE = "Chlorophyll is the pigment that absorbs light."


def upload(client, data=None, name="plants.pdf"):
    response = client.post("/api/documents", files={"file": (name, data or samples.pdf())})
    assert response.status_code == 201, response.text
    return client.get(f"/api/documents/{response.json()['id']}").json()


def events(response):
    assert response.status_code == 200, response.text
    out = []
    for chunk in response.text.strip().split("\n\n"):
        event, data = chunk.split("\n", 1)
        out.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out


def highlight(client, doc, quote=QUOTE, page=1):
    body = {"page": page, "quote": quote, "rects": [{"page": page, "x": 0.1, "y": 0.2, "w": 0.5, "h": 0.02}]}
    response = client.post(f"/api/documents/{doc['id']}/highlights", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_vertical_slice_upload_to_saved_result(client):
    doc = upload(client)
    assert (doc["status"], doc["page_count"], doc["error"]) == ("ready", 2, None)
    blocks = client.get(f"/api/documents/{doc['id']}/blocks").json()
    assert blocks[0] == {"idx": 0, "page": 1, "kind": "heading", "level": 1, "text": "How plants make food"}
    assert [b["kind"] for b in blocks if b["page"] == 1] == ["heading"] + ["paragraph"] * 3
    mark = highlight(client, doc)

    stream = events(client.post(f"/api/highlights/{mark['id']}/ask", json={"mode": "simple"}))
    assert [e for e, _ in stream][-1] == "done" and len(stream) > 2
    answer = stream[-1][1]
    assert "[S1]" in answer["content"] and "S99" not in answer["content"]
    assert answer["citations"][0]["page"] == 1 and answer["citations"][0]["snippet"].startswith("Chlorophyll")

    diagram = client.post(f"/api/highlights/{mark['id']}/diagram", json={}).json()
    assert "flowchart TD" in diagram["content"]

    quiz = client.post(f"/api/highlights/{mark['id']}/quiz", json={}).json()
    assert len(quiz["questions"]) == 3 and set(quiz["questions"][0]) == {"prompt", "options"}
    assert quiz["last_attempt"] is None
    right = [q["options"].index("Right") for q in quiz["questions"]]
    answers = [right[0], right[1], (right[2] + 1) % 4]
    result = client.post(f"/api/quizzes/{quiz['id']}/attempts", json={"answers": answers}).json()
    assert (result["score"], result["total"]) == (2, 3)
    assert [r["correct"] for r in result["results"]] == [True, True, False]
    saved = client.get(f"/api/documents/{doc['id']}/quizzes").json()[0]
    assert saved["last_attempt"]["score"] == 2


def test_explanations_are_cached_and_follow_ups_keep_history(client):
    mark = highlight(client, upload(client))
    url = f"/api/highlights/{mark['id']}/ask"
    client.post(url, json={"mode": "simple"})
    assert [e for e, _ in events(client.post(url, json={"mode": "simple"}))] == ["done"]
    assert len(fake_ollama.requests_seen) == 1
    events(client.post(url, json={"question": "Why does that make leaves green?"}))
    sent = fake_ollama.requests_seen[-1]["messages"]
    assert sent[-1]["content"].startswith("Why does that make leaves green?")
    assert any(m["role"] == "assistant" for m in sent)
    assert len(client.get(f"/api/highlights/{mark['id']}/messages").json()) == 4


def test_only_relevant_passages_are_sent(client):
    paragraphs = [f"Unrelated filler paragraph number {n} about something else." for n in range(60)]
    paragraphs[30] = "Stomata are pores that let carbon dioxide into a leaf."
    doc = upload(client, "\n\n".join(paragraphs).encode(), "long.txt")
    body = {"page": 1, "quote": "Stomata are pores", "block_idx": 30, "start": 0, "end": 17}
    mark = client.post(f"/api/documents/{doc['id']}/highlights", json=body).json()
    client.post(f"/api/highlights/{mark['id']}/ask", json={})
    prompt = fake_ollama.requests_seen[-1]["messages"][-1]["content"]
    assert "Stomata are pores" in prompt and prompt.count("[S") <= 7


@pytest.mark.parametrize("name,data", [("notes.docx", samples.word()), ("notes.txt", samples.text())])
def test_word_and_text_documents(client, name, data):
    doc = upload(client, data, name)
    assert doc["status"] == "ready"
    texts = [b["text"] for b in client.get(f"/api/documents/{doc['id']}/blocks").json()]
    assert any("Chlorophyll" in t for t in texts)


def test_format_detected_from_content_not_name():
    assert detect_format(samples.pdf(), "renamed.txt") == "pdf"
    assert detect_format(samples.word(), "renamed.bin") == "docx"
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("a.txt", "x")
    for data, name in [(archive.getvalue(), "a.docx"), (b"MZ\x00\x01", "a.pdf"), (b"\x00\x01", "a.txt")]:
        with pytest.raises(UnsupportedDocument):
            detect_format(data, name)


def test_bad_uploads_and_duplicates(client):
    assert client.post("/api/documents", files={"file": ("a.exe", b"MZ\x00")}).status_code == 415
    broken = upload(client, b"%PDF-1.7 not really a pdf", "broken.pdf")
    assert broken["status"] == "failed" and broken["error"]


def test_reuploading_the_same_file_returns_the_same_document(client):
    data = samples.pdf()
    first, second = upload(client, data), upload(client, data, "copy.pdf")
    assert first["id"] == second["id"] and len(client.get("/api/documents").json()) == 1


def test_other_users_cannot_reach_anything(make_client):
    owner, stranger = make_client("a@example.com"), make_client("b@example.com")
    doc = upload(owner)
    mark = highlight(owner, doc)
    quiz = owner.post(f"/api/highlights/{mark['id']}/quiz", json={}).json()
    note = owner.post(f"/api/documents/{doc['id']}/notes", json={"body": "private"}).json()
    d, h = doc["id"], mark["id"]
    for method, url, body in [
        ("get", f"/api/documents/{d}", None),
        ("get", f"/api/documents/{d}/file", None),
        ("get", f"/api/documents/{d}/blocks", None),
        ("get", f"/api/documents/{d}/notes", None),
        ("delete", f"/api/documents/{d}", None),
        ("get", f"/api/highlights/{h}/messages", None),
        ("post", f"/api/highlights/{h}/ask", {}),
        ("post", f"/api/highlights/{h}/quiz", {}),
        ("post", f"/api/quizzes/{quiz['id']}/attempts", {"answers": [0, 0, 0]}),
        ("delete", f"/api/notes/{note['id']}", None),
    ]:
        response = stranger.request(method, url, json=body)
        assert response.status_code == 404, (method, url, response.status_code)
    assert stranger.get("/api/documents").json() == []


def test_auth_and_request_guard(make_client):
    anonymous = make_client(None)
    assert anonymous.get("/api/documents").status_code == 401
    assert anonymous.post("/api/auth/logout", headers={"X-Knowviya": ""}).status_code == 403
    user = make_client()
    assert user.post("/api/auth/logout").status_code == 204
    assert user.get("/api/auth/me").status_code == 401
    good = {"email": "learner@example.com", "password": "test-password-123"}
    assert user.post("/api/auth/login", json=good | {"password": "nope"}).status_code == 401
    assert user.post("/api/auth/login", json=good).status_code == 200
    codes = [user.post("/api/auth/login", json=good | {"password": "x"}).status_code for _ in range(10)]
    assert 429 in codes


def test_notes_progress_and_delete(client):
    doc = upload(client)
    url = f"/api/documents/{doc['id']}"
    note = client.post(f"{url}/notes", json={"body": "Revise stomata"}).json()
    client.put(f"/api/notes/{note['id']}", json={"body": "Revised"})
    assert client.get(f"{url}/notes").json()[0]["body"] == "Revised"
    client.patch(url, json={"last_page": 99})
    assert client.get(url).json()["last_page"] == 2
    mark = highlight(client, doc)
    assert client.patch(f"/api/highlights/{mark['id']}", json={"difficult": True}).json()["difficult"]
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_ai_problems_are_reported_not_faked(client, monkeypatch):
    from app import config

    mark = highlight(client, upload(client))
    assert client.get("/api/ai/status").json()["ready"]
    for base, expected in [("http://127.0.0.1:9", "not running"), ("https://ai.example.com", "KNOWVIYA_ALLOW_REMOTE_AI")]:
        monkeypatch.setenv("KNOWVIYA_AI_BASE_URL", base)
        config.get_settings.cache_clear()
        status = client.get("/api/ai/status").json()
        assert not status["ready"] and expected in status["problem"]
        stream = events(client.post(f"/api/highlights/{mark['id']}/ask", json={}))
        assert stream[-1][0] == "error"
    assert client.get(f"/api/highlights/{mark['id']}/messages").json() == []
