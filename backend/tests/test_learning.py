from datetime import timedelta

from app import mastery
from app.models import utcnow

from . import fake_ollama
from .test_workflow import highlight, upload


def history(*marks, difficulty="apply", days_ago=0):
    return [mastery.Evidence(bool(m), difficulty, utcnow() - timedelta(days=days_ago)) for m in marks]


def state(evidence):
    return mastery.evaluate(evidence)["state"]


def test_mastery_needs_evidence_over_time():
    assert state([]) == "encountered"
    assert state(history(1)) != "proficient"  # one lucky answer
    assert state(history(0, 0, 0)) == "learning"
    one_sitting = history(*[1] * 9)
    assert state(one_sitting) == "proficient"  # not mastered without a gap
    assert state(history(*[1] * 9, days_ago=3) + history(1, 1)) == "mastered"
    assert state(history(*[1] * 9, days_ago=3, difficulty="recall") + history(1, difficulty="recall")) == "proficient"
    assert state(history(*[1] * 8, days_ago=2) + history(0)) == "revision"
    assert state(history(*[1] * 8, days_ago=200)) == "revision"


def concepts_of(client, doc):
    reply = client.post(f"/api/documents/{doc['id']}/concepts", json={})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_concepts_prerequisites_practice_and_mastery(client):
    doc = upload(client)
    reply = concepts_of(client, doc)
    by_name = {c["name"]: c for c in reply["concepts"]}
    main, pigment, energy = by_name["Photosynthesis"], by_name["Chlorophyll"], by_name["Energy"]
    assert client.get(f"/api/documents/{doc['id']}").json()["concepts_read_to"] == 7
    assert reply["next_block"] is None and main["block_idx"] == 1 and main["state"] == "encountered"
    assert set(main["requires"]) == {pigment["id"], energy["id"]}
    assert pigment["requires"] == []  # the reverse link would be a loop
    assert energy["block_idx"] is None and energy["state"] == "not_started"
    assert len(concepts_of(client, doc)["concepts"]) == 3  # re-reading adds no duplicates
    assert client.post(f"/api/concepts/{energy['id']}/quiz", json={}).status_code == 409

    url = f"/api/concepts/{main['id']}/quiz"
    quiz = client.post(url, json={}).json()
    assert quiz["difficulty"] == "recall" and "traps" not in str(quiz)
    assert client.post(url, json={}).json()["id"] == quiz["id"]  # open quiz is reused
    right = [q["options"].index("Right") for q in quiz["questions"]]
    answers = [right[0], right[1], (right[2] + 1) % 4]
    result = client.post(f"/api/quizzes/{quiz['id']}/attempts", json={"answers": answers}).json()
    assert result["results"][2]["misconception"] == "Stub mix-up" and result["results"][0]["misconception"] == ""

    def current():
        rows = client.get(f"/api/documents/{doc['id']}/concepts").json()
        return next(c for c in rows if c["id"] == main["id"])

    first = current()
    assert (first["answers"], first["score"], first["state"]) == (3, 0.5, "partial")
    # repeating a quiz whose answers are now known earns nothing
    client.post(f"/api/quizzes/{quiz['id']}/attempts", json={"answers": right})
    assert current()["answers"] == 3 and current()["score"] == first["score"]
    # a new quiz is told not to repeat questions, and counts
    second = client.post(url, json={}).json()
    assert second["id"] != quiz["id"] and second["difficulty"] == "recall"
    assert "Stub question 1" in fake_ollama.requests_seen[-1]["messages"][-1]["content"]
    right = [q["options"].index("Right") for q in second["questions"]]
    client.post(f"/api/quizzes/{second['id']}/attempts", json={"answers": right})
    first = current()
    assert (first["answers"], first["state"]) == (6, "proficient")
    assert client.post(url, json={}).json()["difficulty"] == "transfer"  # harder as the estimate rises
    client.patch(f"/api/concepts/{main['id']}", json={"confidence": 5})
    assert (current()["confidence"], current()["score"]) == (5, first["score"])


def test_cards_are_scheduled_and_counted(client):
    doc = upload(client)
    body = {"front": "What absorbs light?", "back": "Chlorophyll"}
    card = client.post(f"/api/documents/{doc['id']}/cards", json=body).json()
    assert client.post(f"/api/documents/{doc['id']}/cards", json=body).json()["id"] == card["id"]
    assert [c["id"] for c in client.get("/api/cards/due").json()["cards"]] == [card["id"]]
    reviewed = client.post(f"/api/cards/{card['id']}/review", json={"rating": 4}).json()
    assert reviewed["due"] > card["due"]
    assert client.post(f"/api/cards/{card['id']}/review", json={"rating": 3}).status_code == 409
    queue = client.get("/api/cards/due").json()
    assert queue["cards"] == [] and queue["total"] == 1 and queue["next_due"]
    progress = client.get("/api/progress").json()
    assert (progress["documents"], progress["reviews_this_week"], progress["cards_due"]) == (1, 1, 0)


def test_learning_data_is_private_and_deleted_with_the_document(make_client):
    owner, stranger = make_client("a@example.com"), make_client("b@example.com")
    doc = upload(owner)
    highlight(owner, doc)
    concept = concepts_of(owner, doc)["concepts"][0]
    card = owner.post(f"/api/documents/{doc['id']}/cards", json={"front": "f", "back": "b"}).json()
    for method, url, body in [
        ("get", f"/api/documents/{doc['id']}/concepts", None),
        ("post", f"/api/documents/{doc['id']}/concepts", {}),
        ("post", f"/api/documents/{doc['id']}/cards", {"front": "f", "back": "b"}),
        ("patch", f"/api/concepts/{concept['id']}", {"confidence": 1}),
        ("post", f"/api/concepts/{concept['id']}/quiz", {}),
        ("post", f"/api/cards/{card['id']}/review", {"rating": 1}),
        ("delete", f"/api/cards/{card['id']}", None),
    ]:
        assert stranger.request(method, url, json=body).status_code == 404, url
    assert stranger.get("/api/progress").json()["concepts"] == []
    assert stranger.get("/api/cards/due").json()["total"] == 0
    owner.delete(f"/api/documents/{doc['id']}")
    assert owner.get("/api/progress").json()["concepts"] == []
    assert owner.get("/api/cards/due").json()["total"] == 0
