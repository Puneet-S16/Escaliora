import json
import os
from email import policy
from email.parser import BytesParser
from urllib.parse import quote
from urllib.request import urlopen
from uuid import UUID

from sqlalchemy.orm import Session
from test_cases_evidence import add_complaint, client, postgresql_url, signup, stack  # noqa: F401

from app import drafts, handoff
from app.models import Complaint, DraftVersion
from app.security import utc_now


def assert_mailpit(notice_id, message):
    search = "message-id:" + str(notice_id) + "@escaliora.invalid"
    import time

    for _ in range(20):
        with urlopen("http://mailpit:8025/api/v1/search?query=" + quote(search), timeout=6) as res:
            rows = json.load(res)["messages"]
        if rows:
            break
        time.sleep(0.2)
    assert len(rows) == 1 and rows[0]["Subject"] == message["subject"]
    assert rows[0]["To"][0]["Address"] == message["recipient"]
    with urlopen("http://mailpit:8025/api/v1/message/" + rows[0]["ID"] + "/raw", timeout=6) as res:
        mime = BytesParser(policy=policy.default).parsebytes(res.read())
    assert str(mime["Reply-To"]) == message["reply_to"]
    assert (
        mime.get_body(preferencelist=("plain",)).get_content().replace("\r\n", "\n").rstrip("\n")
        == message["body"]
    )
    attachments = list(mime.iter_attachments())
    if "attachment" in message:
        assert len(attachments) == 1 and attachments[0].get_payload(decode=True) == message["attachment"]
    else:
        assert not attachments


def test_exact_company_delivery_and_isolation(client, stack, monkeypatch):  # noqa: F811
    complaint = add_complaint(client)
    path = "/api/v1/complaints/" + complaint["id"]
    recipient = {"recipient": "synthetic-officer@example.com"}
    send_path = path + "/company-email/send"
    preview_path = path + "/company-email/preview"
    assert client.post(preview_path, json=recipient).status_code == 409
    with stack.client() as other:
        signup(other)
        assert other.post(preview_path, json=recipient).status_code == 404
        assert other.post(send_path, json={**recipient, "approval": "0" * 64}).status_code == 404
        assert other.get(path + "/submissions").status_code == 404
    with Session(client.app.state.engine) as db:
        case = db.get(Complaint, UUID(complaint["id"]))
        case.status = "approved"
        snapshot = {
            "facts": ["description"],
            "confirmed": drafts.facts(case),
            "citations": [],
            "sources": [],
            "corpus": "synthetic",
            "remedy": "I request a refund.",
        }
        db.add(
            DraftVersion(
                complaint_id=case.id,
                version=1,
                digest="a" * 64,
                snapshot=snapshot,
                approved_at=utc_now(),
                created_at=utc_now(),
            )
        )
        db.commit()
    monkeypatch.setattr(drafts, "corpus_for", lambda *_: "synthetic")
    messages = []

    real_send = handoff.send_mail

    def deliver(message, notice_id):
        messages.append(message)
        if len(messages) == 1:
            return "failed"
        if os.getenv("AUTH_TEST_DATABASE") == "postgresql":
            assert real_send(message, notice_id) == "sent"
            assert_mailpit(notice_id, message)
        return "sent"

    monkeypatch.setattr(handoff, "send_mail", deliver)
    preview = client.post(preview_path, json=recipient).json()
    token = {"approval": preview["approval"]}
    assert client.post(send_path, json={**token, "recipient": "changed@example.com"}).status_code == 409
    assert not messages
    assert client.post(send_path, json={**recipient, **token}).status_code == 502
    client.post(send_path, json={**recipient, **token}).raise_for_status()
    assert client.post(send_path, json={**recipient, **token}).status_code == 409
    assert messages == [preview["message"]] * 2
    assert messages[0]["reply_to"] == client.get("/api/v1/auth/me").json()["email"]
    assert [r["status"] for r in client.get(path + "/submissions").json()] == ["failed", "sent"]
    assert client.get(path).json()["status"] == "sent"


def test_nch_manual_options_and_docket(client, stack):  # noqa: F811
    from app.nch import RULES, band

    path = "/api/v1/complaints/" + add_complaint(client)["id"]
    kit = path + "/nch-kit"
    assert client.get(kit).status_code == 409
    case_id = UUID(path.rsplit("/", 1)[1])
    with Session(client.app.state.engine) as db:
        db.get(Complaint, case_id).status = "sent"
        db.commit()
    view = client.get(kit).json()
    manual = {
        **view["details"],
        "category": "Option visible only in my chat",
        "nature": "Observed today",
        "industry": "Unlisted industry",
        "state": "Synthetic state",
        "district": "Synthetic district",
        "expectation": "Refund",
        "revision": view["revision"],
    }
    assert manual["value_band"] == "Between 1000-10000"
    for boundary in RULES["nch"]["boundaries_inr"]:
        assert band(boundary) == ""
    assert not any("truncated" in v for a in view["rules"]["categories"].values() for v in a)
    with stack.client() as other:
        signup(other)
        assert other.get(kit).status_code == 404
        assert other.put(kit, json=manual).status_code == 404
        assert other.put(path + "/nch-docket", json={"number": "fixture"}).status_code == 404
    result = client.put(kit, json=manual).json()
    assert result["confirmed"] and result["details"]["category"] == manual["category"]
    assert client.put(kit, json=manual).status_code == 409
    assert client.get(kit).json()["docket"] is None
    client.put(path + "/nch-docket", json={"number": "TEST-0002"}).raise_for_status()
    assert client.get(kit).json()["docket"] == "TEST-0002"
    client.patch(path, json={"company_reference": "Updated"}).raise_for_status()
    assert client.get(kit).status_code == 409


def test_packages_exact_approval_private_previews_and_delivery(client, stack, monkeypatch):  # noqa: F811
    import os
    from io import BytesIO
    from zipfile import ZipFile

    import pymupdf
    from test_cases_evidence import send_file

    from app import packages
    from app.package_files import text_pdf

    path = "/api/v1/complaints/" + add_complaint(client)["id"]
    case_id = UUID(path.rsplit("/", 1)[1])
    row = send_file(
        client, str(case_id), "invoice.pdf", text_pdf("Synthetic invoice", ["Desk lamp for INR 250.00"])
    ).json()
    selection = {"evidence": [row["id"]]}
    with Session(client.app.state.engine) as db:
        case = db.get(Complaint, case_id)
        case.status = "sent"
        db.add(
            DraftVersion(
                complaint_id=case_id,
                version=1,
                snapshot={
                    "confirmed": drafts.facts(case),
                    "facts": ["description", "amount_paid"],
                    "citations": [],
                    "sources": [],
                    "corpus": "fixture",
                    "remedy": "I request a refund.",
                },
                digest="a" * 64,
                approved_at=utc_now(),
                created_at=utc_now(),
            )
        )
        db.commit()
    monkeypatch.setattr(drafts, "corpus_for", lambda *_: "fixture")
    kit = client.get(path + "/nch-kit").json()
    client.put(
        path + "/nch-kit",
        json={
            **kit["details"],
            "industry": "Synthetic industry",
            "nature": "Synthetic option",
            "category": "Synthetic category",
            "expectation": "Refund",
            "district": "District",
            "state": "State",
            "revision": kit["revision"],
        },
    ).raise_for_status()
    live = os.getenv("AUTH_TEST_DATABASE") == "postgresql"
    delivered = []
    if not live:
        monkeypatch.setattr(packages, "send_mail", lambda msg, _: delivered.append(msg) or "sent")
    for venue in ["ejagriti", "nch"]:
        base = path + "/packages/" + venue
        archive = client.post(base + "/prepare", json=selection)
        archive.raise_for_status()
        view = archive.json()
        version = {"version": view["version"]}
        filename = view["files"][0]["name"]
        with stack.client() as other:
            signup(other)
            assert other.post(base + "/prepare", json=selection).status_code == 404
            assert other.post(base + "/approve", json=version).status_code == 404
            assert other.get(base + "/preview", params={**version, "name": filename}).status_code == 404
            assert other.get(base + "/download", params=version).status_code == 404
            assert other.post(base + "/send", json=version).status_code == 404
            assert other.post(base + "/handoff", json=version).status_code == 404
        assert client.get(base + "/download", params=version).status_code == 409
        assert client.post(base + "/handoff", json=version).status_code == 409
        assert client.post(base + "/send", json=version).status_code == 409
        for item in view["files"]:
            preview = client.get(base + "/preview", params={**version, "name": item["name"]})
            preview.raise_for_status()
            if item["name"].endswith(".pdf"):
                assert preview.content.startswith(b"\x89PNG")
        client.post(base + "/approve", json=version).raise_for_status()
        data = client.get(base + "/download", params=version)
        data.raise_for_status()
        with ZipFile(BytesIO(data.content)) as zipfile:
            assert zipfile.testzip() is None
            for name in zipfile.namelist():
                if name.endswith(".pdf"):
                    with pymupdf.open(stream=zipfile.read(name), filetype="pdf") as doc:
                        assert len(doc) >= 1
            if venue == "nch":
                attached = [k for k in zipfile.namelist() if k.startswith("attachments/")]
                assert 1 <= len(attached) <= 3 and all(len(zipfile.read(k)) <= 3_000_000 for k in attached)
        if venue == "nch":
            client.post(base + "/send", json=version).raise_for_status()
            assert client.post(base + "/send", json=version).status_code == 409
            if live:
                sub = client.get(path + "/submissions").json()[-1]["id"]
                assert_mailpit(sub, {**view["mail"], "attachment": data.content})
            else:
                assert delivered[0]["attachment"] == data.content
            assert client.get(path + "/nch-kit").json()["docket"] is None
        client.post(base + "/handoff", json=version).raise_for_status()
        assert client.get(path).json()["status"] == "handed_off"
    client.patch(path, json={"description": "Updated facts"}).raise_for_status()
    assert client.get(base + "/download", params=version).status_code == 409
    assert client.post(base + "/send", json=version).status_code == 409


def test_merge_splits_on_pages_and_rejects_unfit_selection():
    from io import BytesIO
    from random import Random

    import pymupdf
    from PIL import Image

    from app.package_files import merged_files

    parts = []
    for i in range(4):
        image = Image.frombytes("RGB", (100, 100), Random(i).randbytes(30000))
        encoded = BytesIO()
        image.save(encoded, "JPEG", quality=85)
        with pymupdf.open() as pdf:
            pdf.new_page().insert_image(pdf[0].rect, stream=encoded.getvalue())
            parts.append(pdf.tobytes(garbage=4, deflate=True))
    limit = max(map(len, parts)) + 512
    files, locations = merged_files(parts[:3], limit, 3)
    assert len(files) == 3 and all(len(data) <= limit for data in files)
    assert locations == [(1, 1, 1), (2, 1, 1), (3, 1, 1)]
    assert merged_files(parts, limit, 3) is None
    assert merged_files(parts, 100, 3) is None
