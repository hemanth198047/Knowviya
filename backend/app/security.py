import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Cookie, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import AuthSession, User, utcnow

COOKIE = "knowviya_session"
_hasher = PasswordHasher()
_dummy_hash = _hasher.hash("not-a-real-password")
_hits: dict[str, deque] = defaultdict(deque)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored: str | None) -> bool:
    try:  # always hash, so unknown accounts take as long as known ones
        _hasher.verify(stored or _dummy_hash, password)
    except Argon2Error:
        return False
    return stored is not None


def rate_limit(key: str, limit: int, window: int = 60) -> None:
    """In-process limiter; enough for a single server process."""
    now, q = time.monotonic(), _hits[key]
    while q and q[0] <= now - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many requests. Wait a minute and try again.")
    q.append(now)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User, response: Response) -> None:
    s = get_settings()
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(token_hash=_digest(token), user_id=user.id, expires_at=utcnow() + timedelta(days=s.session_days)))
    db.commit()
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="lax", secure=s.cookie_secure, max_age=s.session_days * 86400
    )


def end_session(db: Session, token: str | None, response: Response) -> None:
    if token and (row := db.get(AuthSession, _digest(token))):
        db.delete(row)
        db.commit()
    response.delete_cookie(COOKIE)


def current_user(db: Session = Depends(get_db), knowviya_session: str | None = Cookie(None)) -> User:
    if knowviya_session:
        row = db.get(AuthSession, _digest(knowviya_session))
        if row and row.expires_at > utcnow():
            return db.get(User, row.user_id)
    raise HTTPException(401, "Sign in to continue.")


def owned(db: Session, model, item_id: int, user: User):
    """Fetch a row only if it belongs to the user; 404 otherwise, so ids leak nothing."""
    item = db.get(model, item_id)
    if item is None or item.user_id != user.id:
        raise HTTPException(404, "Not found.")
    return item
