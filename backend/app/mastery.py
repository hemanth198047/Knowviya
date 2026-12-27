"""Transparent, evidence-weighted mastery estimate. Not a scientifically validated measure.

Only the first attempt at each quiz counts, so remembering an answer key earns nothing.
Self-reported confidence is shown beside the estimate and never changes it.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Attempt, Quiz, utcnow

WEIGHTS = {"recall": 1.0, "apply": 1.5, "transfer": 2.0}
HALF_LIFE_DAYS = 45  # older answers count for less
PRIOR_WEIGHT = 1.0  # one unit of doubt, so a single lucky answer is not proficiency
STALE_DAYS = 30
STATES = ["not_started", "encountered", "learning", "partial", "practicing", "proficient", "mastered", "revision"]


@dataclass
class Evidence:
    correct: bool
    difficulty: str
    at: datetime


def evaluate(evidence: list[Evidence], encountered: bool = True, now: datetime | None = None) -> dict:
    now = now or utcnow()
    if not evidence:
        return {"state": "encountered" if encountered else "not_started", "score": 0.0, "answers": 0}
    evidence = sorted(evidence, key=lambda e: e.at)
    weights = [WEIGHTS[e.difficulty] * 0.5 ** (max((now - e.at).days, 0) / HALF_LIFE_DAYS) for e in evidence]
    score = sum(w for w, e in zip(weights, evidence) if e.correct) / (sum(weights) + PRIOR_WEIGHT)
    right = [e for e in evidence if e.correct]
    answers = len(evidence)
    # what the answers showed, ignoring the passage of time
    shown = sum(WEIGHTS[e.difficulty] for e in right) / sum(WEIGHTS[e.difficulty] for e in evidence)
    was_strong = answers >= 4 and shown >= 0.75

    if was_strong and ((now - evidence[-1].at).days > STALE_DAYS or not evidence[-1].correct):
        state = "revision"
    elif (
        score >= 0.85
        and answers >= 6
        and any(e.difficulty != "recall" for e in right)
        and len({e.at.date() for e in right}) >= 2  # remembered after a gap, not only in one sitting
    ):
        state = "mastered"
    elif score >= 0.7 and answers >= 4:
        state = "proficient"
    elif score >= 0.55:
        state = "practicing"
    elif score >= 0.35:
        state = "partial"
    else:
        state = "learning"
    return {"state": state, "score": round(score, 2), "answers": answers}


def next_difficulty(result: dict) -> str:
    if result["state"] in ("not_started", "encountered", "learning", "partial"):
        return "recall"
    return "apply" if result["state"] == "practicing" else "transfer"


def evidence_by_concept(db: Session, user_id: int) -> dict[int, list[Evidence]]:
    rows = db.execute(
        select(Attempt, Quiz)
        .join(Quiz, Attempt.quiz_id == Quiz.id)
        .where(Attempt.user_id == user_id, Quiz.concept_id.is_not(None))
        .order_by(Attempt.id)
    )
    seen: set[int] = set()
    out: dict[int, list[Evidence]] = {}
    for attempt, quiz in rows:
        if quiz.id in seen:
            continue
        seen.add(quiz.id)
        out.setdefault(quiz.concept_id, []).extend(
            Evidence(chosen == q["answer"], quiz.difficulty, attempt.created_at)
            for q, chosen in zip(quiz.questions, attempt.answers)
        )
    return out
