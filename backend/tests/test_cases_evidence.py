import hashlib
import os
from collections.abc import Iterator
from dataclasses import dataclass
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from uuid import UUID, uuid4

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import URL, create_engine, event

from app.config import Settings, database_url
from app.dependencies import require_synthetic_harness
from app.main import create_app
from app.models import Base

ORIGIN = "https://testserver"
MAX_TEST_BYTES = 64 * 1024
PASSWORD = "synthetic_complaint_fixture_password"


@dataclass
class TestStack:
    __test__ = False
    settings: Settings
    sql_url: URL

    def client(self):
        engine = create_engine(self.sql_url, hide_parameters=True)
        if self.sql_url.get_backend_name() == "sqlite":

            @event.listens_for(engine, "connect")
            def enable_foreign_keys(connection, _record):
                connection.execute("PRAGMA foreign_keys=ON")

            Base.metadata.create_all(engine)
        app = create_app(self.settings, engine=engine)
        app.dependency_overrides[require_synthetic_harness] = lambda: None
        return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


@pytest.fixture(scope="module")
def postgresql_url() -> URL | None:
    if os.getenv("AUTH_TEST_DATABASE") != "postgresql":
        return None
    from alembic import command
    from alembic.config import Config

    url = database_url()
    assert url.database and url.database.endswith("_test")
    command.upgrade(Config("alembic.ini"), "head")
    return url


@pytest.fixture
def stack(tmp_path: Path, postgresql_url: URL | None) -> TestStack:
    pg = URL.create("postgresql+psycopg", database="unused")
    settings = Settings(
        app_env="test",
        app_origin=ORIGIN,
        secure_cookies=True,
        session_secret="synthetic-secret-" * 3,
        database_url=postgresql_url or pg,
        private_storage_root=tmp_path / "private",
        max_evidence_bytes=MAX_TEST_BYTES,
    )
    sqlite = URL.create("sqlite+pysqlite", database=str(tmp_path / "app.db"))
    return TestStack(settings, postgresql_url or sqlite)


@pytest.fixture
def client(stack: TestStack) -> Iterator[TestClient]:
    with stack.client() as http:
        signup(http)
        yield http


def signup(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/signup", json={"email": f"{uuid4().hex}@example.com", "password": PASSWORD}
    )
    assert response.status_code == 201, response.text


def add_complaint(client: TestClient) -> dict:
    created = client.post(
        "/api/v1/complaints",
        json={
            "title": "Synthetic replacement request",
            "description": "Recorded chronology",
            "complaint_date": "2026-10-02",
            "company_reference": "CASE-8217",
            "provider": {"name": "Fixture Company"},
            "transaction": {
                "product_name": "Fixture item",
                "amount_paid": "1099.95",
                "purchase_date": "2026-09-29",
                "reference": "ORD-8217",
            },
            "deadline": {"due_at": "2026-10-14T12:45:00+05:30"},
        },
    )
    assert created.status_code == 201, created.text
    return created.json()


def send_file(client: TestClient, case_id: str, name: str, content, **headers):
    return client.post(
        f"/api/v1/complaints/{case_id}/evidence",
        headers={"X-Evidence-Name": quote(name, safe=""), **headers},
        content=content,
    )


def test_case_crud_and_timeline(client: TestClient):
    case = add_complaint(client)
    case_path = f"/api/v1/complaints/{case['id']}"
    assert case["transaction"]["amount_paid"] == "1099.95"
    assert case["deadline"] == {"due_at": "2026-10-14T07:15:00Z", "revision": 1}
    assert case["provider"]["name"] == "Fixture Company"
    found = client.get("/api/v1/complaints").json()
    assert len(found) == 1 and found[0]["id"] == case["id"]
    updated = client.patch(
        case_path,
        json={
            "provider": None,
            "transaction": {"amount_paid": "0"},
            "deadline": {"due_at": "2026-10-20T08:00:00Z"},
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["transaction"]["reference"] == "ORD-8217"
    assert updated.json()["deadline"]["revision"] == 2
    assert updated.json()["provider"] is None
    assert client.patch(case_path, json={"deadline": {"due_at": "2026-10-20T08:00:00"}}).status_code == 422
    assert client.patch(case_path, json={"status": "resolved"}).status_code == 422
    events = client.get(f"{case_path}/timeline").json()
    assert [item["kind"] for item in events] == ["complaint_updated", "complaint_created"]
    assert client.delete(case_path).status_code == 204
    for url in (case_path, f"{case_path}/timeline", f"{case_path}/evidence"):
        assert client.get(url).status_code == 404


def test_every_case_and_evidence_route_is_owner_scoped(stack: TestStack, client: TestClient):
    case = add_complaint(client)
    case_id = case["id"]
    evidence = send_file(client, case_id, "invoice.txt", b"Synthetic invoice")
    assert evidence.status_code == 201, evidence.text
    evidence_id = evidence.json()["id"]
    case_path = f"/api/v1/complaints/{case_id}"
    evidence_path = f"/api/v1/evidence/{evidence_id}"
    with stack.client() as other:
        assert other.get(case_path).status_code == 401
        assert other.get(f"{evidence_path}/preview").status_code == 401
        assert other.post(f"{evidence_path}/extract-page").status_code == 401
        signup(other)
        assert other.post(f"{evidence_path}/extract-page").status_code == 404
        assert other.get("/api/v1/complaints").json() == []
        for url in (
            case_path,
            f"{case_path}/timeline",
            f"{case_path}/evidence",
            evidence_path,
            f"{evidence_path}/preview",
        ):
            assert other.get(url).status_code == 404
        assert other.patch(case_path, json={"title": "Unauthorized"}).status_code == 404
        assert other.delete(case_path).status_code == 404
        assert other.delete(evidence_path).status_code == 404
        assert send_file(other, case_id, "receipt.txt", b"Unauthorized").status_code == 404
    assert client.get(case_path).json()["title"] == case["title"]
    assert client.get(f"{evidence_path}/preview").text == "Synthetic invoice"


def sample_formats() -> list[tuple[str, bytes, str, bytes | None]]:
    with pymupdf.open() as pdf:
        for number in range(2):
            pdf.new_page().insert_text((72, 72), f"Synthetic invoice {number + 1}")
        pdf_bytes = pdf.tobytes()
    image_bytes = BytesIO()
    with Image.new("RGB", (80, 40), "white") as image:
        image.save(image_bytes, format="PNG")
    document = Document()
    document.add_paragraph("DOCX synthetic receipt")
    docx_bytes = BytesIO()
    document.save(docx_bytes)
    email = EmailMessage()
    email["From"] = "consumer@example.com"
    email["Subject"] = "Receipt"
    email.set_content("<p>EML receipt</p><script>check-not-in-preview</script>", subtype="html")
    return [
        ("भुगतान.txt", b"TXT receipt", "text/plain", b"TXT receipt"),
        ("invoice.pdf", pdf_bytes, "application/pdf", None),
        ("picture.png", image_bytes.getvalue(), "image/png", None),
        ("message.eml", email.as_bytes(), "message/rfc822", b"EML receipt"),
        (
            "record.docx",
            docx_bytes.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"DOCX synthetic receipt",
        ),
    ]


def test_formats_hashes_safe_preview_and_delete(client: TestClient, stack: TestStack):
    case_id = add_complaint(client)["id"]
    evidence_ids = []
    for filename, content, mime_type, expected_text in sample_formats():
        saved = send_file(client, case_id, filename, content, **{"Content-Type": "text/html"})
        assert saved.status_code == 201, saved.text
        item = saved.json()
        evidence_ids.append(item["id"])
        assert item["name"] == filename and item["mime_type"] == mime_type
        assert item["size_bytes"] == len(content) and item["sha256"] == hashlib.sha256(content).hexdigest()
        evidence_path = f"/api/v1/evidence/{item['id']}"
        assert client.get(evidence_path).json() == item
        preview = client.get(f"{evidence_path}/preview")
        assert preview.status_code == 200
        assert preview.headers["Cache-Control"] == "no-store"
        assert "sandbox" in preview.headers["Content-Security-Policy"]
        if expected_text:
            assert preview.headers["Content-Type"].startswith("text/plain")
            assert expected_text in preview.content and b"check-not-in-preview" not in preview.content
        else:
            assert preview.headers["Content-Type"] == "image/png"
            assert preview.content.startswith(b"\x89PNG")
        pages = 2 if filename.endswith(".pdf") else 1
        assert item["preview_pages"] == pages
        assert client.get(f"{evidence_path}/preview?page={pages}").status_code == 200
        assert client.get(f"{evidence_path}/preview?page={pages + 1}").status_code == 404
        assert client.post(f"{evidence_path}/extract-page?page={pages + 1}").status_code == 404
        if not mime_type.startswith("image/"):
            extracted = client.post(f"{evidence_path}/extract-page?page={pages}")
            assert extracted.status_code == 200
            data = extracted.json()
            assert data["method"] == "text" and data["evidence_id"] == item["id"] and data["page"] == pages
            assert (expected_text or b"Synthetic invoice 2").decode() in data["text"]
    root = stack.settings.private_storage_root
    assert len(list(root.iterdir())) == 5
    assert all(len(path.name) == 32 for path in root.iterdir())
    assert client.delete(f"/api/v1/evidence/{evidence_ids[0]}").status_code == 204
    assert len(list(root.iterdir())) == 4
    assert client.get(f"/api/v1/evidence/{evidence_ids[0]}").status_code == 404
    events = client.get(f"/api/v1/complaints/{case_id}/timeline").json()
    assert [event["kind"] for event in events].count("evidence_added") == 5
    assert events[0]["kind"] == "evidence_removed"
    assert client.delete(f"/api/v1/complaints/{case_id}").status_code == 204
    assert list(root.iterdir()) == []


def test_rejected_uploads_leave_no_rows_or_files(client: TestClient, stack: TestStack):
    case_id = add_complaint(client)["id"]
    assert send_file(client, case_id, "../bad.txt", b"anything").status_code == 400
    assert send_file(client, case_id, "bad.pdf", b"Not a PDF").status_code == 415
    assert send_file(client, case_id, "bad.png", b"<script>anything</script>").status_code == 415
    assert send_file(client, case_id, "bad.txt", b"\x00\x01").status_code == 415
    assert send_file(client, case_id, "bad.docx", b"Not a zip").status_code == 415
    assert send_file(client, case_id, "bad.eml", b"Not an email").status_code == 415
    assert send_file(client, case_id, "bad.exe", b"anything").status_code == 415
    assert send_file(client, case_id, "empty.txt", b"").status_code == 422
    assert send_file(client, case_id, "large.txt", b"x" * (MAX_TEST_BYTES + 1)).status_code == 413
    assert send_file(client, case_id, "chunked.txt", iter([b"x" * MAX_TEST_BYTES, b"x"])).status_code == 413
    assert (
        send_file(client, case_id, "cut.txt", iter([b"small"]), **{"X-Evidence-Size": "99"}).status_code == 400
    )
    assert client.get(f"/api/v1/complaints/{case_id}/evidence").json() == []
    assert list(stack.settings.private_storage_root.iterdir()) == []


def test_complaint_and_original_survive_new_application_process_instance(stack: TestStack):
    with stack.client() as first:
        signup(first)
        cookie = first.cookies[stack.settings.cookie_name]
        case_id = add_complaint(first)["id"]
        upload = send_file(first, case_id, "receipt.txt", b"restart fixture")
        assert upload.status_code == 201, upload.text
        prior = upload.json()

    with stack.client() as restarted:
        restarted.cookies.set(stack.settings.cookie_name, cookie)
        case_path = f"/api/v1/complaints/{case_id}"
        assert restarted.get(case_path).json()["company_reference"] == "CASE-8217"
        assert restarted.get(f"{case_path}/evidence").json() == [prior]
        assert restarted.get(f"/api/v1/evidence/{prior['id']}/preview").content == b"restart fixture"


def test_storage_failure_before_publish_is_retryable(client: TestClient, stack: TestStack, monkeypatch):
    case_id = add_complaint(client)["id"]

    def write_failed(*_args):
        raise OSError("synthetic path unavailable")

    with monkeypatch.context() as failure:
        failure.setattr("app.evidence.publish_staged_file", write_failed)
        rejected = send_file(client, case_id, "receipt.txt", b"Fixture")
        assert rejected.status_code == 503
        assert "synthetic path" not in rejected.text

    assert client.get(f"/api/v1/complaints/{case_id}/evidence").json() == []
    assert list(stack.settings.private_storage_root.iterdir()) == []
    assert send_file(client, case_id, "receipt.txt", b"Fixture").status_code == 201


def test_private_cleanup_resumes_after_application_restart(stack: TestStack, monkeypatch):
    with stack.client() as first:
        signup(first)
        cookie = first.cookies[stack.settings.cookie_name]
        case_id = add_complaint(first)["id"]
        saved = send_file(first, case_id, "receipt.txt", b"Fixture")
        assert saved.status_code == 201
        evidence_path = f"/api/v1/evidence/{saved.json()['id']}"
        original = next(stack.settings.private_storage_root.iterdir())
        unlink = Path.unlink

        def disk_busy(path, *args, **kwargs):
            if path == original:
                raise PermissionError("synthetic disk failure")
            return unlink(path, *args, **kwargs)

        with monkeypatch.context() as failure:
            failure.setattr(Path, "unlink", disk_busy)
            assert first.delete(evidence_path).status_code == 204
        assert original.exists()
        assert first.get(f"{evidence_path}/preview").status_code == 404

    with stack.client() as restarted:
        restarted.cookies.set(stack.settings.cookie_name, cookie)
        assert restarted.get(evidence_path).status_code == 404
        assert not original.exists()


def test_analysis_consent_and_ownership(stack, client, monkeypatch):
    from app import analysis
    from app.inference import Analysis, Fact

    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:1234/v1")
    calls = []

    def fake_infer(endpoint, body):
        calls.append(endpoint)
        assert "ABCDE1234F" not in str(body)
        return Analysis(
            category="other",
            summaries={"Document 1, page 1": "Receipt"},
            fields={
                "product_name": Fact(
                    value="Receipt", source="Document 1, page 1", quote="Receipt", confidence=0.9
                )
            },
            missing_evidence=[],
        )

    monkeypatch.setattr(analysis, "infer", fake_infer)
    case_id = add_complaint(client)["id"]
    send_file(
        client,
        case_id,
        "receipt.txt",
        b"Receipt. PAN ABCDE1234F. Aadhaar 1234 5678 9012. Bank account: 1234567",
    )
    path = f"/api/v1/complaints/{case_id}/analysis"
    preview = client.post(path + "/preview").json()
    payload = str(preview["request"])
    assert all(value not in payload for value in ["ABCDE1234F", "1234 5678 9012", "1234567"])
    approval = {"request_id": preview["id"], "approved_version": preview["version"]}
    with stack.client() as other:
        signup(other)
        assert other.get(path + "/facts").status_code == 404
        assert other.post(path + "/preview").status_code == 404
        assert other.post(path + "/run", json=approval).status_code == 404
        assert other.delete(path + "/" + preview["id"]).status_code == 404
    assert client.delete(path + "/" + preview["id"]).status_code == 204
    assert client.post(path + "/run", json=approval).status_code == 409
    preview = client.post(path + "/preview").json()
    approval["request_id"] = preview["id"]
    monkeypatch.setenv("LLM_MODEL", "changed")
    assert client.post(path + "/run", json=approval).status_code == 409
    assert not calls
    monkeypatch.setenv("LLM_MODEL", "test-model")
    response = client.post(path + "/run", json=approval)
    assert response.status_code == 200
    assert len(client.get(path + "/facts").json()) == 1
    fact_path = path + "/facts/" + response.json()["fact_ids"]["product_name"]
    assert client.get(f"/api/v1/complaints/{case_id}").json()["transaction"]["product_name"] == "Fixture item"
    with stack.client() as other:
        signup(other)
        assert other.patch(fact_path, json={"decision": "confirm"}).status_code == 404
    corrected = client.patch(fact_path, json={"decision": "confirm", "value": "Corrected item"})
    assert corrected.json()["transaction"]["product_name"] == "Corrected item"
    assert client.patch(fact_path, json={"decision": "reject"}).status_code == 409
    assert client.post(path + "/run", json=approval).status_code == 409
    assert not client.get(path + "/facts").json()
    assert len(calls) == 1


def test_uncertain_ocr_requires_transcription_and_retains_both_readings(client, monkeypatch):
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app import analysis
    from app.extraction import PageReading
    from app.inference import Analysis, Fact
    from app.models import AnalysisOCRPage

    monkeypatch.setenv("LLM_MODEL", "test")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:1234/v1")
    page = PageReading("Email: itemO7@example.com", "Email: item07@example.com")
    monkeypatch.setattr(analysis, "read_page", lambda *args: page)

    def provider(endpoint, body):
        assert "item07@example.com" not in str(body)
        return Analysis(
            category="other",
            summaries={"Document 1, page 1": "Receipt"},
            missing_evidence=[],
            fields={
                "seller_contact": Fact(
                    value="itemO7@example.com", quote=page.text, source="Document 1, page 1", confidence=1
                )
            },
        )

    monkeypatch.setattr(analysis, "infer", provider)
    case_id = add_complaint(client)["id"]
    upload = send_file(client, case_id, "upload.txt", b"Receipt").json()
    path = f"/api/v1/complaints/{case_id}/analysis"
    prepared = client.post(path + "/preview").json()
    done = client.post(
        path + "/run", json={"request_id": prepared["id"], "approved_version": prepared["version"]}
    )
    assert done.json()["analysis"]["fields"]["seller_contact"] is None
    (row,) = client.get(path + "/facts").json()
    assert row["uncertain"] and row["quote"] == page.text and row["evidence_id"] == upload["id"]
    with Session(client.app.state.engine) as db:
        snapshot = db.scalar(select(AnalysisOCRPage).where(AnalysisOCRPage.request_id == UUID(prepared["id"])))
        assert (
            snapshot.raw_ocr == page.original_ocr and snapshot.processed_ocr == page.text and snapshot.page == 1
        )
    route = path + "/facts/" + row["id"]
    assert client.patch(route, json={"decision": "confirm"}).status_code == 422
    assert client.patch(route, json={"decision": "confirm", "value": "item07@example.com"}).status_code == 200


def test_deadline_restart_and_approval(stack, client):
    from datetime import UTC, datetime, timedelta

    from app.worker import tick

    case = add_complaint(client)
    path = "/api/v1/complaints/" + case["id"]
    due = datetime(2026, 10, 14, 7, 15, tzinfo=UTC)
    sender_calls = []

    def sender(message, notice_id):
        sender_calls.append((message, notice_id))
        return "sent"

    assert client.post(path + "/actions", json={"action": "escalate"}).status_code == 409
    for action in ["register", "await_response"]:
        assert client.post(path + "/actions", json={"action": action}).status_code == 200
    reminder = path + "/deadline/mail-"
    preview = client.get(reminder + "preview").json()
    assert "12:45:00 IST" in preview["body"]
    with stack.client() as other:
        signup(other)
        assert other.get(reminder + "preview").status_code == 404
        for endpoint, data in [
            ("/actions", {"action": "resolve"}),
            ("/responses", {"outcome": "resolved"}),
            ("/deadline/mail-approval", {"version": preview["version"]}),
        ]:
            assert other.post(path + endpoint, json=data).status_code == 404
        assert other.delete(reminder + "approval").status_code == 404
    assert client.post(reminder + "approval", json={"version": preview["version"]}).status_code == 200
    engine = client.app.state.engine
    tick(engine, due - timedelta(seconds=1), sender)
    assert client.get(path).json()["status"] == "awaiting_response"
    tick(engine, due, sender)
    assert client.get(path).json()["status"] == "overdue"
    with stack.client() as restarted:
        tick(restarted.app.state.engine, due + timedelta(seconds=45), sender)
        signup(restarted)
        assert restarted.get("/api/v1/notifications").json() == []
        assert restarted.patch("/api/v1/notifications/" + str(sender_calls[0][1])).status_code == 404
    assert len(sender_calls) == 1
    notices = client.get("/api/v1/notifications").json()
    assert len(notices) == 1 and notices[0]["mail_state"] == "sent"
    assert client.patch("/api/v1/notifications/" + notices[0]["id"]).json()["read"]
    assert client.post(path + "/responses", json={"outcome": "partly_resolved"}).json()["status"] == "responded"
    assert client.post(path + "/actions", json={"action": "escalate"}).json()["status"] == "escalation_drafting"


def test_deadline_edit_revoke_and_response(client):
    from datetime import UTC, datetime

    from app.worker import tick

    path = "/api/v1/complaints/" + add_complaint(client)["id"]
    base = path + "/deadline/mail-"
    old = client.get(base + "preview").json()["version"]
    assert client.post(base + "approval", json={"version": old}).status_code == 200
    client.patch(path, json={"deadline": None}).raise_for_status()
    client.patch(path, json={"deadline": {"due_at": "2026-10-14T07:15:00Z"}}).raise_for_status()
    assert client.post(base + "approval", json={"version": old}).status_code == 409
    version = client.get(base + "preview").json()["version"]
    client.post(base + "approval", json={"version": version}).raise_for_status()
    client.delete(base + "approval").raise_for_status()
    for action in ["register", "await_response"]:
        client.post(path + "/actions", json={"action": action}).raise_for_status()
    tick(client.app.state.engine, datetime(2026, 10, 15, tzinfo=UTC), lambda *_: pytest.fail("unapproved send"))
    assert client.get("/api/v1/notifications").json()[0]["mail_state"] == "unapproved"
    for outcome in ["no_real_answer", "rejected", "resolved"]:
        state = client.post(path + "/responses", json={"outcome": outcome}).json()["status"]
        assert state == ("resolved" if outcome == "resolved" else "responded")
    assert client.post(path + "/actions", json={"action": "close"}).json()["status"] == "closed"


@pytest.mark.skipif(
    os.getenv("AUTH_TEST_DATABASE") != "postgresql", reason="requires Compose PostgreSQL and Mailpit"
)
def test_worker_process_restart_one_mailpit_delivery(client):
    import json
    import subprocess
    import sys
    import time
    from urllib.request import urlopen

    path = "/api/v1/complaints/" + add_complaint(client)["id"]
    preview = client.get(path + "/deadline/mail-preview").json()
    client.post(path + "/deadline/mail-approval", json={"version": preview["version"]}).raise_for_status()
    for action in ["register", "await_response"]:
        client.post(path + "/actions", json={"action": action}).raise_for_status()
    # Start two independent processes on the dedicated test DB. Both see the same elapsed deadline.
    script = (
        "from datetime import UTC, datetime; from sqlalchemy import create_engine; "
        "from app.worker import tick; from app.config import database_url; "
        "tick(create_engine(database_url()), datetime(2026,10,15,tzinfo=UTC))"
    )
    for _ in range(2):
        subprocess.run([sys.executable, "-c", script], check=True, timeout=30)
    rows = client.get("/api/v1/notifications").json()
    assert len(rows) == 1 and rows[0]["mail_state"] == "sent"
    url = "http://mailpit:8025/api/v1/search?query=" + quote("to:" + preview["recipient"])
    for _ in range(20):
        with urlopen(url, timeout=5) as result:
            found = json.load(result)
        if found["messages"]:
            break
        time.sleep(0.2)
    assert len(found["messages"]) == 1
    assert found["messages"][0]["Subject"] == preview["subject"]


@pytest.mark.parametrize("delivery", ["failed", "delivery_unknown"])
def test_delivery_retry_requires_known_failure(client, delivery):
    from datetime import UTC, datetime

    from app.worker import tick

    path = "/api/v1/complaints/" + add_complaint(client)["id"]
    base = path + "/deadline/mail-"
    version = {"version": client.get(base + "preview").json()["version"]}
    client.post(base + "approval", json=version).raise_for_status()
    for action in ["register", "await_response"]:
        client.post(path + "/actions", json={"action": action}).raise_for_status()
    now = datetime(2026, 10, 15, tzinfo=UTC)
    tick(client.app.state.engine, now, lambda *_: delivery)
    assert client.get("/api/v1/notifications").json()[0]["mail_state"] == delivery
    tick(client.app.state.engine, now, lambda *_: pytest.fail("unexpected automatic retry"))
    retry = client.post(base + "approval", json=version)
    if delivery == "delivery_unknown":
        assert retry.status_code == 409
    else:
        retry.raise_for_status()
        tick(client.app.state.engine, now, lambda *_: "sent")
        assert client.get("/api/v1/notifications").json()[0]["mail_state"] == "sent"
