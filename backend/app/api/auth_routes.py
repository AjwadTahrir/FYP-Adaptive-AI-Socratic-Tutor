from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DB

from app.auth import current_user, make_token, verify_password
from app.db import get_db
from app.models import User
from app.schemas import LoginIn

router = APIRouter(prefix="/auth")

MAX_FAILED, LOCK_S = 5, 15 * 60                      # FR11-5; kept in memory, so per backend process
_failed: dict[str, list[float]] = {}


@router.post("/login")
def login(body: LoginIn, db: DB = Depends(get_db)):
    email = body.email.strip().lower()
    recent = [t for t in _failed.get(email, []) if time.monotonic() - t < LOCK_S]
    if len(recent) >= MAX_FAILED:
        raise HTTPException(429, "too many failed logins, try again in 15 minutes")
    user = db.scalars(select(User).where(func.lower(User.email) == email)).first()
    if user is None or not verify_password(body.password, user.password_hash):
        if len(_failed) > 10_000:                    # someone is trying random addresses
            _failed.clear()
        _failed[email] = recent + [time.monotonic()]
        raise HTTPException(401, "wrong email or password")
    _failed.pop(email, None)
    return {"token": make_token(user), "role": user.role}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "role": user.role}
