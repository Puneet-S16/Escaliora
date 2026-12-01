"""Exercise normal complaint inputs and inspect the downloaded PDFs without an LLM."""

from io import BytesIO
from zipfile import ZipFile

import pymupdf
from sqlalchemy import text
from test_cases_evidence import client, postgresql_url, send_file, stack  # noqa: F401

from app import handoff
from app.dependencies import require_synthetic_harness
from app.manual_sources import CATALOG_ID, install_catalog


def test_local_manual_package(client, monkeypatch):  # noqa: F811
    client.app.dependency_overrides.pop(require_synthetic_harness)
    engine = client.app.state.engine
    if engine.dialect.name == "sqlite":
        with engine.begin() as db:
            db.execute(
                text("CREATE TABLE source_corpora (digest TEXT PRIMARY KEY, manifest JSON, indexed_at TEXT)")
            )
            db.execute(
                text("CREATE TABLE source_approvals (user_id TEXT PRIMARY KEY, corpus TEXT, approved_at TEXT)")
            )
            install_catalog(db)
        monkeypatch.setattr(handoff, "send_mail", lambda *_: "sent")
    root = "/api/v1"
    case = client.post(
        root + "/complaints",
        json={
            "title": "Receipt for missing binder",
            "description": "The stationery order never arrived.",
            "provider": {"name": "Stationery shop"},
        },
    )
    case.raise_for_status()
    case_id = case.json()["id"]
    path = root + "/complaints/" + case_id
    receipt = send_file(client, case_id, "receipt.txt", b"Binder order LOCAL-784. Amount paid INR 683.50.")
    receipt.raise_for_status()
    client.patch(
        path, json={"transaction": {"reference": "LOCAL-784", "amount_paid": "683.50"}}
    ).raise_for_status()
    for suffix in ("/analysis/preview", "/analysis/run", "/draft/preview", "/draft/generate"):
        assert client.post(path + suffix, json={}).status_code == 403
    for action in ("register", "await_response"):
        client.post(path + "/actions", json={"action": action}).raise_for_status()
    client.post(path + "/responses", json={"outcome": "rejected"}).raise_for_status()
    client.post(path + "/actions", json={"action": "escalate"}).raise_for_status()
    version = {"version": CATALOG_ID}
    assert client.post(path + "/draft/manual", json=version).status_code == 409
    catalog = client.get(root + "/source-corpora").json()
    assert any(row["digest"] == CATALOG_ID and row["manifest"]["documents"] for row in catalog["available"])
    rows = client.get(root + "/source-corpora/" + CATALOG_ID).json()
    selected = next(row for row in rows if "forty-eight hours" in row["passage"])
    client.put(root + "/source-approval", json=version).raise_for_status()
    draft = client.post(path + "/draft/manual", json=version)
    draft.raise_for_status()
    v1 = draft.json()
    assert v1["model"] == "manual" and not v1["approved"] and v1["citations"] == []
    edit = {"version": v1["digest"], "facts": v1["facts"], "remedy": "I request a refund."}
    assert client.put(path + "/draft", json={**edit, "citations": ["invented"]}).status_code == 422
    saved = client.put(path + "/draft", json={**edit, "citations": [selected["citation"]]}).json()
    assert saved["version"] == 2 and not saved["approved"]
    client.post(path + "/draft/approve", json={"version": saved["digest"]}).raise_for_status()
    recipient = {"recipient": "stationery@example.com"}
    mail = client.post(path + "/company-email/preview", json=recipient).json()
    assert selected["passage"] in mail["message"]["body"] and mail["route"] == "Private Mailpit catcher"
    client.post(
        path + "/company-email/send", json={**recipient, "approval": mail["approval"]}
    ).raise_for_status()
    kit = client.get(path + "/nch-kit").json()
    client.put(
        path + "/nch-kit",
        json={
            **kit["details"],
            "company_complaint": False,
            "industry": "Stationery",
            "nature": "Non delivery",
            "category": "Shopping",
            "expectation": "Refund",
            "state": "Delhi",
            "district": "New Delhi",
            "revision": kit["revision"],
        },
    ).raise_for_status()
    for target, draft_name, evidence_name in [
        ("ejagriti", "04-complaint.pdf", "annexures/annexure-1.pdf"),
        ("nch", "approved-draft.pdf", "attachments/evidence-1.pdf"),
    ]:
        base = path + "/packages/" + target
        package = client.post(base + "/prepare", json={"evidence": [receipt.json()["id"]]})
        package.raise_for_status()
        version = {"version": package.json()["version"]}
        assert client.get(base + "/download", params=version).status_code == 409
        client.post(base + "/approve", json=version).raise_for_status()
        response = client.get(base + "/download", params=version)
        response.raise_for_status()
        with ZipFile(BytesIO(response.content)) as archive:

            def read_pdf(name):
                with pymupdf.open(stream=archive.read(name), filetype="pdf") as doc:
                    return " ".join(" ".join(page.get_text() for page in doc).split())

            complaint = read_pdf(draft_name)
            for value in ("LOCAL-784", "683.50", "I request a refund.", "forty-eight hours"):
                assert value in complaint
            assert "Binder order LOCAL-784. Amount paid INR 683.50." in read_pdf(evidence_name)
