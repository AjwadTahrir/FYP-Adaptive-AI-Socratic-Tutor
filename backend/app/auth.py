"""Logins for the researcher and the pedagogy collaborator (FR10-1), and the
learner's participant code, sent as the X-Participant header."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session as DB

from app.config import settings
from app.db import get_db
from app.models import Participant, User

ALGO = "HS256"


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except ValueError:
        return False


def make_token(user: User) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"sub": str(user.user_id), "role": user.role, "exp": exp}, settings.jwt_secret, algorithm=ALGO)


def current_user(authorization: str = Header(default=""), db: DB = Depends(get_db)) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "login required")
    try:
        data = jwt.decode(authorization[7:], settings.jwt_secret, algorithms=[ALGO])
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid or expired login")
    user = db.get(User, int(data["sub"]))
    if not user:
        raise HTTPException(401, "unknown user")
    return user


def researcher(user: User = Depends(current_user)) -> User:
    if user.role != "researcher":
        raise HTTPException(403, "researcher only")
    return user


def reviewer(user: User = Depends(current_user)) -> User:
    if user.role not in ("researcher", "collaborator"):
        raise HTTPException(403, "not allowed")
    return user


def lecturer(user: User = Depends(current_user)) -> User:
    if user.role not in ("researcher", "lecturer"):
        raise HTTPException(403, "lecturer only")
    return user


def current_participant(x_participant: str = Header(default=""), db: DB = Depends(get_db)) -> Participant:
    p = db.get(Participant, x_participant.strip().upper()) if x_participant else None
    if not p:
        raise HTTPException(401, "unknown participant code")
    return p
