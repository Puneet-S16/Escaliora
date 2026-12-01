import json
import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session
from test_cases_evidence import add_complaint, client, postgresql_url, signup, stack  # noqa: F401

from app import drafts
from app.retrieval import digest, embeddings, retrieve


@pytest.mark.skipif(os.getenv("AUTH_TEST_DATABASE") != "postgresql", reason="requires Compose pgvector")
def test_real_vector_retrieval_and_private_source_approval(client, stack):  # noqa: F811
    sentence = "Synthetic retailer received a request to repair a desk lamp."
    vector = embeddings([sentence])[0]
    assert len(vector) == 384
    engine = client.app.state.engine
    corpus = digest(["fixture", str(uuid4())])
    user_id = client.get("/api/v1/auth/me").json()["id"]
    with engine.begin() as db:
        db.execute(text("INSERT INTO source_corpora VALUES (:c, '{}', now())"), {"c": corpus})
        db.execute(
            text("""INSERT INTO source_chunks VALUES (:c,'fixture','{}',:p,CAST(:v AS vector))"""),
            {"c": corpus, "v": json.dumps(vector), "p": sentence},
        )
    try:
        client.put("/api/v1/source-approval", json={"version": corpus}).raise_for_status()
        with Session(engine) as db:
            selected, rows = retrieve(db, user_id, sentence)
        assert selected == corpus and rows[0]["citation"] == "fixture" and rows[0]["score"] > 0.99
        with stack.client() as other:
            signup(other)
            assert other.get("/api/v1/source-corpora").json()["approved"] is None
            with Session(engine) as db, pytest.raises(ValueError, match="approve"):
                retrieve(db, other.get("/api/v1/auth/me").json()["id"], sentence)
    finally:
        with engine.begin() as db:
            db.execute(text("DELETE FROM source_approvals WHERE corpus=:c"), {"c": corpus})
            db.execute(text("DELETE FROM source_corpora WHERE digest=:c"), {"c": corpus})


def test_exact_request_edit_and_private_draft(client, stack, monkeypatch):  # noqa: F811
    path = "/api/v1/complaints/" + add_complaint(client)["id"]
    for action in ["register", "await_response"]:
        client.post(path + "/actions", json={"action": action}).raise_for_status()
    client.post(path + "/responses", json={"outcome": "rejected"}).raise_for_status()
    client.post(path + "/actions", json={"action": "escalate"}).raise_for_status()
    client.patch(path, json={"description": "PAN ABCDE1234F"}).raise_for_status()
    sources = [
        {
            "citation": "x",
            "metadata": {"title": "Fixture", "location": "page 1"},
            "passage": "Synthetic passage.",
            "score": 1.0,
        }
    ]
    monkeypatch.setattr(drafts, "retrieve", lambda *_: ("fixture", sources))
    monkeypatch.setattr(drafts, "corpus_for", lambda *_: "fixture")
    monkeypatch.setattr(
        drafts, "destination", lambda: ("http://localhost/v1/chat/completions", "fixture-model")
    )
    calls = []

    def complete(url, body, diagnostics):
        calls.append(body)
        assert "ABCDE1234F" not in json.dumps(body)
        return json.dumps({"choices": [{"message": {"content": json.dumps({"citations": ["x", "unknown"]})}}]})

    monkeypatch.setattr(drafts, "provider_completion", complete)
    base = path + "/draft"
    consent = client.post(base + "/preview").json()
    assert not calls
    assert client.post(base + "/generate", json={"version": "f" * 64}).status_code == 409
    result = client.post(base + "/generate", json={"version": consent["version"]}).json()
    assert len(calls) == 1 and result["rejected"] == 1 and result["citations"] == ["x"]
    assert client.post(base + "/generate", json={"version": consent["version"]}).status_code == 409
    ver = {"version": result["digest"]}
    with stack.client() as other:
        signup(other)
        assert other.get(base).status_code == 404
        for endpoint, body in [("/preview", {}), ("/generate", ver), ("/approve", ver)]:
            assert other.post(base + endpoint, json=body).status_code == 404
        assert (
            other.put(
                base, json={**ver, "facts": [], "citations": [], "remedy": "I request repair."}
            ).status_code
            == 404
        )
    client.post(base + "/approve", json=ver).raise_for_status()
    edited = client.put(
        base, json={**ver, "facts": ["description"], "citations": [], "remedy": "I request a refund."}
    ).json()
    assert edited["version"] == 2 and not edited["approved"]
    assert client.post(base + "/approve", json=ver).status_code == 409
    assert client.get(base).json()["citations"] == []
    client.post(base + "/approve", json={"version": edited["digest"]}).raise_for_status()
    client.patch(path, json={"description": "New description"}).raise_for_status()
    assert not client.get(base).json()["approved"]
    assert client.post(base + "/approve", json={"version": edited["digest"]}).status_code == 409
