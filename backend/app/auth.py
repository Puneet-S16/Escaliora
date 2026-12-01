import secrets
from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator
from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.dependencies import AppSettings, CurrentUser, Database, session_digest
from app.models import AuthRateLimit, User, UserSession
from app.security import hash_password, keyed_digest, password_matches, utc_now

router = APIRouter(prefix="/auth", tags=["auth"])
MAILBOX_ATTEMPTS = 8
NETWORK_ATTEMPTS = 100
WINDOW_SECONDS = 300


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Annotated[EmailStr, Field(max_length=254)]
    password: Annotated[SecretStr, Field(min_length=12, max_length=256, repr=False)]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: str) -> str:
        return email.lower()


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str


def consume_auth_quota(
    request: Request, database: Database, settings: AppSettings, email: str, now: datetime
) -> None:
    seconds_remaining = WINDOW_SECONDS - int(now.timestamp()) % WINDOW_SECONDS
    window_end = (now + timedelta(seconds=seconds_remaining)).replace(microsecond=0)
    peer = request.client.host if request.client else "unknown"
    for purpose, value, limit in (
        ("auth-network", peer, NETWORK_ATTEMPTS),
        ("auth-mailbox", email, MAILBOX_ATTEMPTS),
    ):
        bucket = keyed_digest(settings.session_secret, purpose, value)
        statement = insert(AuthRateLimit).values(bucket=bucket, attempts=1, window_end=window_end)
        attempts = database.scalar(
            statement.on_conflict_do_update(
                index_elements=[AuthRateLimit.bucket],
                set_={
                    "attempts": case(
                        (AuthRateLimit.window_end == window_end, AuthRateLimit.attempts + 1),
                        else_=1,
                    ),
                    "window_end": window_end,
                },
                where=AuthRateLimit.window_end <= window_end,
            ).returning(AuthRateLimit.attempts)
        )
        if attempts is None or attempts > limit:
            database.commit()
            raise HTTPException(
                429, "Too many attempts. Try again shortly.", headers={"Retry-After": str(seconds_remaining)}
            )
    database.commit()


def start_session(
    request: Request, response: Response, database: Database, settings: AppSettings, user: User, now: datetime
) -> None:
    previous = session_digest(request, settings)
    if previous:
        database.execute(
            update(UserSession)
            .where(UserSession.token_digest == previous, UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
    token = secrets.token_urlsafe(32)
    database.add(
        UserSession(
            token_digest=keyed_digest(settings.session_secret, "session", token),
            user_id=user.id,
            created_at=now,
            expires_at=now + timedelta(seconds=settings.session_seconds),
        )
    )
    database.execute(delete(UserSession).where(UserSession.expires_at <= now))
    database.execute(delete(AuthRateLimit).where(AuthRateLimit.window_end < now - timedelta(days=1)))
    database.commit()
    response.set_cookie(
        settings.cookie_name,
        token,
        max_age=settings.session_seconds,
        secure=settings.secure_cookies,
        httponly=True,
        samesite="lax",
        path="/",
    )


@router.post("/signup", response_model=Account, status_code=201)
def signup(
    credentials: Credentials, request: Request, response: Response, database: Database, settings: AppSettings
) -> User:
    now = utc_now()
    consume_auth_quota(request, database, settings, credentials.email, now)
    user = User(
        email=credentials.email,
        password_hash=hash_password(credentials.password.get_secret_value()),
        created_at=now,
    )
    database.add(user)
    try:
        database.flush()
    except IntegrityError as error:
        database.rollback()
        raise HTTPException(409, "An account already uses that email.") from error
    start_session(request, response, database, settings, user, now)
    return user


@router.post("/login", response_model=Account)
def login(
    credentials: Credentials, request: Request, response: Response, database: Database, settings: AppSettings
) -> User:
    now = utc_now()
    consume_auth_quota(request, database, settings, credentials.email, now)
    user = database.scalar(select(User).where(User.email == credentials.email))
    encoded = user.password_hash if user else request.app.state.dummy_hash
    valid = password_matches(credentials.password.get_secret_value(), encoded)
    if not valid or not user:
        raise HTTPException(401, "Email or password is incorrect.")
    start_session(request, response, database, settings, user, now)
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, database: Database, settings: AppSettings) -> Response:
    digest = session_digest(request, settings)
    if digest:
        database.execute(
            update(UserSession)
            .where(UserSession.token_digest == digest, UserSession.revoked_at.is_(None))
            .values(revoked_at=utc_now())
        )
        database.commit()
    response = Response(status_code=204)
    response.delete_cookie(
        settings.cookie_name, path="/", secure=settings.secure_cookies, httponly=True, samesite="lax"
    )
    return response


@router.get("/me", response_model=Account)
def me(user: CurrentUser) -> User:
    return user
