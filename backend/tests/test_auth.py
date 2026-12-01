import os
from datetime import UTC, datetime, timedelta
from unittest import TestCase
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine, select, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.config import Settings, database_url
from app.main import create_app
from app.models import Base, User, UserSession

PASSWORD = "synthetic_test_password"
NOW = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


class TestAuth(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.postgresql = os.getenv("AUTH_TEST_DATABASE") == "postgresql"
        cls.url = URL.create("postgresql+psycopg", database="unused")
        if cls.postgresql:
            from alembic import command
            from alembic.config import Config

            cls.url = database_url()
            if not cls.url.database or not cls.url.database.endswith("_test"):
                raise RuntimeError("Configure a dedicated PostgreSQL database ending in _test")
            command.upgrade(Config("alembic.ini"), "head")
        if os.getenv("AUTH_TEST_DATABASE") not in {None, "postgresql"}:
            raise RuntimeError("Unknown AUTH_TEST_DATABASE")

    def setUp(self):
        self.origin = "https://testserver"
        self.settings = Settings(
            app_env="test",
            app_origin=self.origin,
            secure_cookies=True,
            session_secret="synthetic-secret-" * 3,
            database_url=self.url,
        )
        self.engine = (
            create_engine(self.url, hide_parameters=True)
            if self.postgresql
            else create_engine(
                "sqlite+pysqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
            )
        )
        self.addCleanup(self.engine.dispose)
        if not self.postgresql:
            Base.metadata.create_all(self.engine)
        self.app = create_app(self.settings, engine=self.engine)
        self.client = self.open_client(uuid4().hex)
        # Hold the quota clock inside one window during the tests.
        self.clock = self.enterContext(patch("app.auth.utc_now", return_value=NOW))
        self.enterContext(patch("app.dependencies.utc_now", return_value=NOW))

    def open_client(self, peer: str) -> TestClient:
        return self.enterContext(
            TestClient(self.app, base_url=self.origin, headers={"Origin": self.origin}, client=(peer, 12345))
        )

    def signup(self, client: TestClient, password: str = PASSWORD) -> tuple[str, str]:
        email = f"{uuid4().hex}@example.com"
        result = client.post("/api/v1/auth/signup", json={"email": email, "password": password})
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(result.json()["email"], email)
        self.assertEqual(set(result.json()), {"id", "email"})
        return email, result.json()["id"]

    def test_health_and_password_are_real(self):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        self.assertEqual(self.client.get("/health/ready").status_code, 200)
        email, _ = self.signup(self.client)
        token = self.client.cookies[self.settings.cookie_name]
        with Session(self.engine) as database:
            user = database.scalar(select(User).where(User.email == email))
            self.assertTrue(user.password_hash.startswith("$argon2id$"))
            self.assertNotIn(PASSWORD, user.password_hash)
            stored = database.scalar(select(UserSession).where(UserSession.user_id == user.id))
            self.assertNotEqual(stored.token_digest, token)
            self.assertEqual(len(stored.token_digest), 64)

    def test_readiness_requires_auth_schema(self):
        empty_engine = create_engine(
            "sqlite+pysqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        empty_app = create_app(self.settings, engine=empty_engine)
        with TestClient(empty_app, base_url=self.origin) as empty_client:
            self.assertEqual(empty_client.get("/health/live").status_code, 200)
            self.assertEqual(empty_client.get("/health/ready").status_code, 503)

    def test_two_accounts_are_isolated_and_logout_only_revokes_own_session(self):
        second_client = self.open_client(uuid4().hex)
        first, first_id = self.signup(self.client)
        second, second_id = self.signup(second_client, "second_fixture_password")
        self.assertNotEqual(first_id, second_id)
        unauthorized = self.client.post("/api/v1/auth/login", json={"email": second, "password": PASSWORD})
        self.assertEqual(unauthorized.status_code, 401)
        before = self.client.get("/api/v1/auth/me", params={"user_id": second_id, "email": second})
        self.assertEqual(before.json(), {"id": first_id, "email": first})
        self.assertEqual(before.headers["Cache-Control"], "no-store")
        logout = self.client.post("/api/v1/auth/logout", json={"user_id": second_id})
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(self.client.get("/api/v1/auth/me").status_code, 401)
        self.assertEqual(second_client.get("/api/v1/auth/me").json(), {"id": second_id, "email": second})

    def test_cookie_flags_rotation_and_expiration(self):
        email, user_id = self.signup(self.client)
        previous = self.client.cookies[self.settings.cookie_name]
        result = self.client.post("/api/v1/auth/login", json={"email": email.upper(), "password": PASSWORD})
        self.assertEqual(result.status_code, 200, result.text)
        cookie = result.headers["Set-Cookie"]
        for part in ("__Host-escaliora_session=", "HttpOnly", "Secure", "SameSite=lax", "Path=/"):
            self.assertIn(part, cookie)
        self.assertNotIn("Domain=", cookie)
        self.assertNotEqual(self.client.cookies[self.settings.cookie_name], previous)
        old_client = self.open_client(uuid4().hex)
        old_client.cookies.set(self.settings.cookie_name, previous)
        self.assertEqual(old_client.get("/api/v1/auth/me").status_code, 401)
        with Session(self.engine) as database:
            database.execute(
                update(UserSession).where(UserSession.user_id == UUID(user_id)).values(expires_at=NOW)
            )
            database.commit()
        self.assertEqual(self.client.get("/api/v1/auth/me").status_code, 401)

    def test_mutations_reject_cross_origin_and_validation_never_echoes_credentials(self):
        self.assertEqual(self.client.get("/api/v1/auth/me").status_code, 401)
        email, _ = self.signup(self.client)
        for route in ("login", "signup", "logout"):
            for origin in ("https://foreign.example", "null"):
                disallowed = self.client.post(
                    f"/api/v1/auth/{route}",
                    headers={"Origin": origin},
                    json={"email": email, "password": PASSWORD},
                )
                self.assertEqual(disallowed.status_code, 403)
        no_origin = self.enterContext(TestClient(self.app, base_url=self.origin))
        self.assertEqual(no_origin.post("/api/v1/auth/logout").status_code, 403)
        invalid = self.client.post("/api/v1/auth/signup", json={"email": "sensitive", "password": "private"})
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn("sensitive", invalid.text)
        self.assertNotIn("private", invalid.text)

    def test_rate_limit_persists_across_clients_and_recovers_next_window(self):
        email = f"{uuid4().hex}@example.com"
        first = self.client
        second = self.open_client(uuid4().hex)
        for client in [first, second] * 4:
            result = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
            self.assertEqual(result.status_code, 401, result.text)
        denied = second.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
        self.assertEqual(denied.status_code, 429)
        self.assertEqual(denied.headers["Retry-After"], "300")
        self.clock.return_value += timedelta(minutes=5)
        retried = first.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
        self.assertEqual(retried.status_code, 401)

    def test_peer_rate_limit_ignores_untrusted_forwarding_headers(self):
        with patch("app.auth.NETWORK_ATTEMPTS", 2):
            for position, expected in enumerate((401, 401, 429), start=1):
                result = self.client.post(
                    "/api/v1/auth/login",
                    json={"email": f"{uuid4().hex}@example.com", "password": PASSWORD},
                    headers={"X-Forwarded-For": f"192.0.2.{position}"},
                )
                self.assertEqual(result.status_code, expected, result.text)
