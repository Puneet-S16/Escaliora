import hashlib

import pymupdf
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.evaluate_retrieval import approved_evaluator_user
from app.legal_sources import passages, validate_quotation


def test_evaluation_preflight_requires_matching_corpus_and_explicit_app_approval():
    with Session(create_engine("sqlite://")) as db:
        db.execute(text("CREATE TABLE source_corpora (digest text)"))
        db.execute(text("CREATE TABLE source_approvals (user_id text, corpus text)"))
        with pytest.raises(ValueError, match="Index"):
            approved_evaluator_user(db, "current")
        db.execute(text("INSERT INTO source_corpora VALUES ('current')"))
        db.execute(text("INSERT INTO source_approvals VALUES ('a','old')"))
        with pytest.raises(ValueError, match="approve"):
            approved_evaluator_user(db, "current")
        db.execute(text("INSERT INTO source_approvals VALUES ('b','current')"))
        assert approved_evaluator_user(db, "current") == "b"
        with pytest.raises(ValueError, match="approve"):
            approved_evaluator_user(db, "current", "a")
        db.execute(text("INSERT INTO source_approvals VALUES ('c','current')"))
        with pytest.raises(ValueError, match="Multiple"):
            approved_evaluator_user(db, "current")
        assert approved_evaluator_user(db, "current", "b") == "b"


def test_pending_pdf_preserves_page_and_rejects_mismatched_citations(tmp_path):
    path = tmp_path / "synthetic.pdf"
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Synthetic statement with qualification.")
        doc.new_page().insert_text((72, 72), "Separate synthetic requirement.")
        doc.new_page()
        doc.save(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    rows, missing = passages(path, digest)
    assert [r.location for r in rows] == ["page 1", "page 2"]
    assert missing == ["page 3"]
    first, second = rows
    assert validate_quotation(first.text, first.citation, rows) == first
    for claim, cite in [(first.text, second.citation), ("Synthetic statement", first.citation)]:
        with pytest.raises(ValueError):
            validate_quotation(claim, cite, rows)
    with pytest.raises(ValueError, match="hash mismatch"):
        passages(path, "0" * 64)


def test_html_guidance_retains_heading_and_ignores_navigation(tmp_path):
    path = tmp_path / "synthetic.html"
    path.write_bytes(b"<nav><li>Navigation</li></nav><h2>Registration</h2><p>Sample method.</p>")
    rows, missing = passages(path, hashlib.sha256(path.read_bytes()).hexdigest())
    assert [(r.location, r.text) for r in rows] == [("Registration", "Sample method.")]
    assert not missing


def test_scoring_requires_all_mandatory_labels_and_reviewed_support():
    from app.score_retrieval import score

    questions = [{"id": i, "required_labels": ["one", "two"] if i < 28 else []} for i in range(36)]
    runs = [
        {
            "id": i,
            "retrieved": [{"labels": ["one"], "citation": "a", "score": 0.9}],
            "claims": [{"text": "Unreviewed", "citation": "a"}],
            "status": "answered",
        }
        for i in range(28)
    ]
    runs += [{"id": i, "status": "not found"} for i in range(28, 35)]
    result = score(questions, runs, [])
    assert result["complete_hits"] == result["covered"] == 0
    assert result["unsupported_or_unreviewed_claims"] == result["valid_citations"] == 28
    assert result["correct_abstentions"] == 7
    assert not result["retrieval_and_claim_gates"]["all_questions_processed"]
