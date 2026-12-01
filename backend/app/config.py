import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import URL


@dataclass(frozen=True)
class Settings:
    app_env: str
    app_origin: str
    secure_cookies: bool
    session_secret: str = field(repr=False)
    database_url: URL = field(repr=False)
    session_seconds: int = 60 * 60 * 24 * 7
    private_storage_root: Path = Path("/var/lib/escaliora/private")
    max_evidence_bytes: int = 20 * 1024 * 1024

    def __post_init__(self) -> None:
        origin = urlsplit(self.app_origin)
        if origin.scheme not in {"http", "https"} or not origin.hostname:
            raise ValueError("APP_ORIGIN must be an HTTP(S) origin")
        if origin.path or origin.query or origin.fragment or origin.username or origin.password:
            raise ValueError("APP_ORIGIN must contain only scheme, host, and optional port")
        if self.app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test or production")
        if len(self.session_secret) < 32:
            raise ValueError("SESSION_SECRET must contain at least 32 characters")
        if self.app_env == "production" and (origin.scheme != "https" or not self.secure_cookies):
            raise ValueError("Production requires HTTPS and Secure session cookies")
        if self.database_url.drivername != "postgresql+psycopg":
            raise ValueError("PostgreSQL with the Psycopg driver is required")
        if not 1 <= self.max_evidence_bytes <= 100 * 1024 * 1024:
            raise ValueError("MAX_EVIDENCE_BYTES must be between 1 byte and 100 MiB")

    @property
    def cookie_name(self) -> str:
        return "__Host-escaliora_session" if self.secure_cookies else "escaliora_session"


def database_url() -> URL:
    return URL.create(
        "postgresql+psycopg",
        username=os.environ.get("POSTGRES_USER", "escaliora"),
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("POSTGRES_HOST", "db"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=os.environ.get("POSTGRES_DB", "escaliora"),
    )


def load_settings() -> Settings:
    return Settings(
        app_env=os.environ.get("APP_ENV", "development"),
        app_origin=os.environ.get("APP_ORIGIN", "http://localhost:3000"),
        secure_cookies=os.environ.get("SECURE_COOKIES", "false").lower() == "true",
        session_secret=os.environ["SESSION_SECRET"],
        database_url=database_url(),
        private_storage_root=Path(os.environ.get("PRIVATE_STORAGE_ROOT", "/var/lib/escaliora/private")),
        max_evidence_bytes=int(os.environ.get("MAX_EVIDENCE_BYTES", str(20 * 1024 * 1024))),
    )
