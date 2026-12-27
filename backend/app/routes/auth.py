from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import (
    COOKIE,
    current_user,
    end_session,
    hash_password,
    rate_limit,
    start_session,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Register(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=10, max_length=200)


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


def public(user: User) -> dict:
    return {"id": user.id, "email": user.email, "name": user.name}


@router.post("/register", status_code=201)
def register(body: Register, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limit(f"register:{request.client.host}", 10)
    user = User(email=body.email.lower(), name=body.name.strip(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists.")
    start_session(db, user, response)
    return public(user)


@router.post("/login")
def login(body: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limit(f"login:{request.client.host}:{body.email.lower()}", 8)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(401, "Email or password is incorrect.")
    start_session(db, user, response)
    return public(user)


@router.post("/logout", status_code=204)
def logout(response: Response, db: Session = Depends(get_db), token: str | None = Cookie(None, alias=COOKIE)):
    end_session(db, token, response)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return public(user)
