"""Concepts, prerequisites, mastery, flashcards and progress."""

from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fsrs import Card as FsrsCard
from fsrs import Rating, Scheduler
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import mastery
from ..ai import tutor
from ..ai.providers import AIError
from ..db import get_db
from ..models import Attempt, Card, Concept, Document, Prerequisite, Quiz, Review, User, utcnow
from ..retrieval import document_blocks, relevant
from ..security import current_user, owned, rate_limit
from .quizzes import public as public_quiz
from .tutor import AI_LIMIT, DiagramRequest, get_provider_or_503

router = APIRouter(prefix="/api", tags=["learning"])
SECTION_CHARS = 6000
scheduler = Scheduler()


def concept_list(db: Session, user: User, concepts: list[Concept]) -> list[dict]:
    evidence = mastery.evidence_by_concept(db, user.id)
    ids = [c.id for c in concepts]
    links = list(db.scalars(select(Prerequisite).where(Prerequisite.concept_id.in_(ids))))
    results = {c.id: mastery.evaluate(evidence.get(c.id, []), encountered=c.block_idx is not None) for c in concepts}
    return [
        {
            "id": c.id,
            "document_id": c.document_id,
            "name": c.name,
            "definition": c.definition,
            "block_idx": c.block_idx,
            "confidence": c.confidence,
            "requires": [p.requires_id for p in links if p.concept_id == c.id],
            **results[c.id],
        }
        for c in concepts
    ]


def document_concepts(db: Session, document_id: int) -> list[Concept]:
    return list(db.scalars(select(Concept).where(Concept.document_id == document_id).order_by(Concept.id)))


@router.get("/documents/{document_id}/concepts")
def list_concepts(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Document, document_id, user)
    return concept_list(db, user, document_concepts(db, document_id))


class Extract(DiagramRequest):
    from_block: int = Field(0, ge=0)


def reaches(links: set[tuple[int, int]], start: int, goal: int) -> bool:
    stack, seen = [start], set()
    while stack:
        node = stack.pop()
        if node == goal:
            return True
        if node not in seen:
            seen.add(node)
            stack += [r for c, r in links if c == node]
    return False


@router.post("/documents/{document_id}/concepts")
def extract_concepts(
    document_id: int, body: Extract, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    """Reads one section at a time; `next_block` tells the client where to continue."""
    doc = owned(db, Document, document_id, user)
    blocks = [b for b in document_blocks(db, document_id) if b.idx >= body.from_block]
    section, size = [], 0
    for block in blocks:
        if section and size + len(block.text) > SECTION_CHARS:
            break
        section.append(block)
        size += len(block.text)
    if not section:
        raise HTTPException(409, "There is no more text to read in this document.")
    rate_limit(f"ai:{user.id}", AI_LIMIT)
    provider = get_provider_or_503()
    try:
        found = tutor.find_concepts(provider, section, body.language)
    except AIError as exc:
        raise HTTPException(503, str(exc))

    known = {c.key: c for c in document_concepts(db, document_id)}

    def concept(name: str) -> Concept:
        name = " ".join(name.split())[:120]
        key = name.casefold()[:120]
        if key not in known:
            known[key] = Concept(user_id=user.id, document_id=document_id, name=name, key=key, definition="")
            db.add(known[key])
            db.flush()
        return known[key]

    for item in found:
        row = concept(item.name)
        source = section[item.source - 1] if 1 <= item.source <= len(section) else section[0]
        if row.block_idx is None:
            row.definition, row.block_idx = item.definition, source.idx
    ids = [c.id for c in known.values()]
    links = {
        (p.concept_id, p.requires_id)
        for p in db.scalars(select(Prerequisite).where(Prerequisite.concept_id.in_(ids)))
    }
    for item in found:
        row = concept(item.name)
        for name in filter(str.strip, item.prerequisites):
            needed = concept(name)
            # never create a loop: "A needs B" is dropped if B already needs A
            if needed.id != row.id and (row.id, needed.id) not in links and not reaches(links, needed.id, row.id):
                links.add((row.id, needed.id))
                db.add(Prerequisite(concept_id=row.id, requires_id=needed.id))
    doc.concepts_read_to = max(doc.concepts_read_to, section[-1].idx + 1)
    db.commit()
    return {
        "concepts": concept_list(db, user, document_concepts(db, document_id)),
        "next_block": section[-1].idx + 1 if len(section) < len(blocks) else None,
    }


class Confidence(BaseModel):
    confidence: int = Field(ge=1, le=5)


@router.patch("/concepts/{concept_id}", status_code=204)
def rate_confidence(
    concept_id: int, body: Confidence, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    owned(db, Concept, concept_id, user).confidence = body.confidence
    db.commit()


@router.post("/concepts/{concept_id}/quiz", status_code=201)
def practise(concept_id: int, body: DiagramRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """A fresh quiz whose difficulty follows the current estimate."""
    concept = owned(db, Concept, concept_id, user)
    earlier = list(db.scalars(select(Quiz).where(Quiz.concept_id == concept.id).order_by(Quiz.id.desc()).limit(3)))
    tried = set(db.scalars(select(Attempt.quiz_id).where(Attempt.user_id == user.id)))
    if earlier and earlier[0].id not in tried:
        return public_quiz(db, earlier[0])  # finish the open one first
    rate_limit(f"ai:{user.id}", AI_LIMIT)
    provider = get_provider_or_503()
    blocks = document_blocks(db, concept.document_id)
    home = [b for b in blocks if b.idx == concept.block_idx]
    passages = home + [b for b in relevant(blocks, f"{concept.name} {concept.definition}", 5) if b not in home]
    if concept.block_idx is None or not passages:
        raise HTTPException(409, "This document does not explain this concept, so it cannot be quizzed from it.")
    result = mastery.evaluate(mastery.evidence_by_concept(db, user.id).get(concept.id, []))
    difficulty = mastery.next_difficulty(result)
    avoid = [q["prompt"] for quiz in earlier for q in quiz.questions]
    try:
        questions = tutor.make_quiz(provider, concept.name, passages, body.language, difficulty, avoid)
    except AIError as exc:
        raise HTTPException(503, str(exc))
    quiz = Quiz(
        user_id=user.id,
        document_id=concept.document_id,
        concept_id=concept.id,
        difficulty=difficulty,
        questions=questions,
        model=provider.model,
    )
    db.add(quiz)
    db.commit()
    return public_quiz(db, quiz)


class NewCard(BaseModel):
    front: str = Field(min_length=1, max_length=2000)
    back: str = Field(min_length=1, max_length=4000)


def public_card(card: Card) -> dict:
    return {
        "id": card.id,
        "document_id": card.document_id,
        "front": card.front,
        "back": card.back,
        "due": card.due.isoformat() + "Z",
    }


@router.post("/documents/{document_id}/cards", status_code=201)
def create_card(document_id: int, body: NewCard, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Document, document_id, user)
    same = select(Card).where(Card.document_id == document_id, Card.front == body.front, Card.back == body.back)
    if existing := db.scalar(same):
        return public_card(existing)
    card = Card(
        user_id=user.id,
        document_id=document_id,
        front=body.front,
        back=body.back,
        schedule=FsrsCard().to_dict(),
        due=utcnow(),
    )
    db.add(card)
    db.commit()
    return public_card(card)


@router.get("/cards/due")
def due_cards(user: User = Depends(current_user), db: Session = Depends(get_db)):
    mine = select(Card).where(Card.user_id == user.id)
    due = list(db.scalars(mine.where(Card.due <= utcnow()).order_by(Card.due).limit(50)))
    total = db.scalar(select(func.count()).select_from(Card).where(Card.user_id == user.id))
    upcoming = db.scalar(select(func.min(Card.due)).where(Card.user_id == user.id, Card.due > utcnow()))
    return {
        "cards": [public_card(c) for c in due],
        "total": total,
        "next_due": upcoming.isoformat() + "Z" if upcoming else None,
    }


class Grade(BaseModel):
    rating: int = Field(ge=1, le=4)  # FSRS: again, hard, good, easy


@router.post("/cards/{card_id}/review")
def review_card(card_id: int, body: Grade, user: User = Depends(current_user), db: Session = Depends(get_db)):
    card = owned(db, Card, card_id, user)
    if card.due > utcnow():
        raise HTTPException(409, "This card is not due yet.")
    updated, _ = scheduler.review_card(FsrsCard.from_dict(card.schedule), Rating(body.rating))
    card.schedule = updated.to_dict()
    card.due = updated.due.astimezone(timezone.utc).replace(tzinfo=None)
    db.add(Review(user_id=user.id, card_id=card.id, rating=body.rating))
    db.commit()
    return public_card(card)


@router.delete("/cards/{card_id}", status_code=204)
def delete_card(card_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, Card, card_id, user))
    db.commit()


@router.get("/progress")
def progress(user: User = Depends(current_user), db: Session = Depends(get_db)):
    concepts = list(db.scalars(select(Concept).where(Concept.user_id == user.id).order_by(Concept.id)))
    titles = dict(db.execute(select(Document.id, Document.title).where(Document.user_id == user.id)).all())
    attempts = list(db.scalars(select(Attempt).where(Attempt.user_id == user.id)))
    week = utcnow() - timedelta(days=7)
    reviews = db.scalar(
        select(func.count()).select_from(Review).where(Review.user_id == user.id, Review.created_at >= week)
    )
    due = db.scalar(select(func.count()).select_from(Card).where(Card.user_id == user.id, Card.due <= utcnow()))
    return {
        "documents": len(titles),
        "quiz_answers": sum(a.total for a in attempts),
        "quiz_correct": sum(a.score for a in attempts),
        "reviews_this_week": reviews,
        "cards_due": due,
        "concepts": [c | {"document": titles[c["document_id"]]} for c in concept_list(db, user, concepts)],
    }
