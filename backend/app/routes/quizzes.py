from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import tutor
from ..ai.providers import AIError
from ..db import get_db
from ..models import Attempt, Document, Highlight, Quiz, User
from ..retrieval import context_for
from ..security import current_user, owned, rate_limit
from .tutor import AI_LIMIT, DiagramRequest, get_provider_or_503

router = APIRouter(prefix="/api", tags=["quizzes"])


def trap(question: dict, chosen: int) -> str:
    traps = question.get("traps") or []
    return traps[chosen] if chosen != question["answer"] and chosen < len(traps) else ""


def graded(quiz: Quiz, attempt: Attempt) -> dict:
    return {
        "score": attempt.score,
        "total": attempt.total,
        "results": [
            {
                "chosen": chosen,
                "answer": q["answer"],
                "correct": chosen == q["answer"],
                "explanation": q["explanation"],
                "misconception": trap(q, chosen),
                "page": q["page"],
                "block_idx": q["block_idx"],
            }
            for q, chosen in zip(quiz.questions, attempt.answers)
        ],
    }


def public(db: Session, quiz: Quiz) -> dict:
    """Answers and explanations appear only inside an attempt's result."""
    last = db.scalar(select(Attempt).where(Attempt.quiz_id == quiz.id).order_by(Attempt.id.desc()).limit(1))
    return {
        "id": quiz.id,
        "highlight_id": quiz.highlight_id,
        "concept_id": quiz.concept_id,
        "difficulty": quiz.difficulty,
        "questions": [{"prompt": q["prompt"], "options": q["options"]} for q in quiz.questions],
        "last_attempt": graded(quiz, last) if last else None,
    }


@router.post("/highlights/{highlight_id}/quiz", status_code=201)
def create_quiz(
    highlight_id: int, body: DiagramRequest, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    highlight = owned(db, Highlight, highlight_id, user)
    rate_limit(f"ai:{user.id}", AI_LIMIT)
    provider = get_provider_or_503()
    blocks = context_for(db, highlight)
    if not blocks:
        raise HTTPException(409, "There is no readable text around this selection.")
    try:
        questions = tutor.make_quiz(provider, highlight.quote, blocks, body.language)
    except AIError as exc:
        raise HTTPException(503, str(exc))
    quiz = Quiz(
        user_id=user.id,
        document_id=highlight.document_id,
        highlight_id=highlight.id,
        questions=questions,
        model=provider.model,
    )
    db.add(quiz)
    db.commit()
    return public(db, quiz)


@router.get("/documents/{document_id}/quizzes")
def list_quizzes(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    owned(db, Document, document_id, user)
    rows = db.scalars(select(Quiz).where(Quiz.document_id == document_id).order_by(Quiz.id.desc()))
    return [public(db, q) for q in rows]


class Answers(BaseModel):
    answers: list[int] = Field(max_length=20)


@router.post("/quizzes/{quiz_id}/attempts", status_code=201)
def attempt_quiz(quiz_id: int, body: Answers, user: User = Depends(current_user), db: Session = Depends(get_db)):
    quiz = owned(db, Quiz, quiz_id, user)
    if len(body.answers) != len(quiz.questions) or any(
        not 0 <= a < len(q["options"]) for a, q in zip(body.answers, quiz.questions)
    ):
        raise HTTPException(422, "Answer every question before checking.")
    score = sum(a == q["answer"] for a, q in zip(body.answers, quiz.questions))
    attempt = Attempt(user_id=user.id, quiz_id=quiz.id, answers=body.answers, score=score, total=len(quiz.questions))
    db.add(attempt)
    db.commit()
    return graded(quiz, attempt)
