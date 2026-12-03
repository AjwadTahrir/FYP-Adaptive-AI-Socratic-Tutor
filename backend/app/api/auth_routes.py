from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DB

from app.auth import current_user, make_token, verify_password
from app.db import get_db
from app.models import User
from app.schemas import LoginIn

router = APIRouter(prefix="/auth")


@router.post("/login")
def login(body: LoginIn, db: DB = Depends(get_db)):
    user = db.scalars(select(User).where(func.lower(User.email) == body.email.strip().lower())).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "wrong email or password")
    return {"token": make_token(user), "role": user.role}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "role": user.role}
