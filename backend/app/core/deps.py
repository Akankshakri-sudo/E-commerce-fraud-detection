"""FastAPI dependencies: DB session, current user, role-based access control."""
from __future__ import annotations

from typing import Callable

import jwt as pyjwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.app.core import security
from backend.app.core.config import settings
from backend.app.db.session import SessionLocal
from backend.app.models import User

ROLES = ("ADMIN", "ANALYST", "INVESTIGATOR")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _extract_token(request: Request) -> str:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[7:]
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Not authenticated",
                        headers={"WWW-Authenticate": "Bearer"})


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _extract_token(request)
    credentials_error = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                      detail="Invalid or expired token",
                                      headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = security.decode_token(token)
    except pyjwt.PyJWTError:
        raise credentials_error
    username = payload.get("sub")
    if not username:
        raise credentials_error
    user = db.query(User).filter(User.username == username).first()
    if user is None or not user.is_active:
        raise credentials_error
    return user


def require_roles(*allowed: str) -> Callable:
    """Route guard: `Depends(require_roles('ADMIN', 'ANALYST'))`."""
    allowed_upper = tuple(r.upper() for r in allowed)

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_upper:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Requires role in {allowed_upper}")
        return user

    return checker
