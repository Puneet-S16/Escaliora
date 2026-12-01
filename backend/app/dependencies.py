from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import User, UserSession
from app.security import keyed_digest, utc_now


def get_database(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as database:
        yield database


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


Database = Annotated[Session, Depends(get_database)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def session_digest(request: Request, settings: Settings) -> str | None:
    token = request.cookies.get(settings.cookie_name)
    if not token or len(token) != 43:
        return None
    return keyed_digest(settings.session_secret, "session", token)


def current_user(request: Request, database: Database, settings: AppSettings) -> User:
    digest = session_digest(request, settings)
    if digest:
        user = database.scalar(
            select(User)
            .join(UserSession, UserSession.user_id == User.id)
            .where(
                UserSession.token_digest == digest,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > utc_now(),
            )
        )
        if user:
            return user
    raise HTTPException(401, "Sign in to continue.")


CurrentUser = Annotated[User, Depends(current_user)]


def require_synthetic_harness():
    raise HTTPException(403, "Review the evidence and prepare the draft locally.")
