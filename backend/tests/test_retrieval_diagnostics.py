import json

import pytest

from app import drafts, evaluate_retrieval
from app.evaluate_retrieval import failed_selection
from app.inference import ModelUnavailable, ProviderUnavailable
from app.retrieval import include_linked_subject, linked_subject


def test_linked_subject_adds_a_distinct_supported_heading():
    dense = [{"citation": str(i)} for i in range(5)]
    linked = {"citation": "fee", "metadata": {"title": "Commission rules", "section": "Filing fees"}}
    assert [
        r["citation"]
        for r in include_linked_subject(
            dense, [linked], linked_subject("Which amendment applies to filing fees?")
        )
    ] == ["0", "fee", "1", "2", "3"]
    assert include_linked_subject(dense, [linked], "unrelated registration steps") == dense
    assert linked_subject("Where are filing fees specified?") == ""


def test_retrieval_only_never_calls_selector(monkeypatch):
    rows = [{"metadata": {"sha256": "sha", "location": "page 2"}, "citation": "x", "score": 0.5}]
    monkeypatch.setattr(evaluate_retrieval, "retrieve", lambda *_: ("approved", rows))
    monkeypatch.setattr(
        evaluate_retrieval, "benchmark_select", lambda *_: pytest.fail("unexpected provider request")
    )
    for labels, hit in [(["sha/page 2"], True), (["sha/page 2", "sha/page 3"], False)]:
        trace = {"diagnostic": {}}
        evaluate_retrieval.evaluate_case(
            None,
            None,
            "approved",
            {"question": "text", "required_labels": labels},
            None,
            None,
            trace,
            retrieval_only=True,
        )
        assert trace["status"] == "retrieval_only" and trace["complete_hit_at_5"] is hit


@pytest.mark.parametrize(
    ("raw", "stage"),
    [
        (b"private-text", "envelope_json"),
        (b'{"choices":[]}', "completion_envelope"),
        (b'{"choices":[{"message":{"content":"private-text"}}]}', "completion_json"),
        (b'{"choices":[{"message":{"content":"{\\"private-text\\":0}"}}]}', "citation_schema"),
    ],
)
def test_safe_selector_diagnostics(monkeypatch, raw, stage):
    monkeypatch.setattr(drafts, "provider_completion", lambda *_: raw)
    details = {}
    with pytest.raises(ValueError):
        drafts.select_sources("", {}, [], details)
    assert details["stage"] == stage
    assert "private-text" not in json.dumps(details)


def test_http_diagnostic_survives_wrapper(monkeypatch):
    def unavailable(_url, _body, details):
        details.update(stage="provider_http", http_status=503)
        raise ModelUnavailable("sensitive-message")

    monkeypatch.setattr(drafts, "provider_completion", unavailable)
    details = {}
    with pytest.raises(ValueError):
        drafts.select_sources("", {}, [], details)
    assert details == {"stage": "provider_http", "http_status": 503}


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        (["private-value"], "array"),
        ("private-value", "string"),
        (None, "null"),
        (True, "boolean"),
        (1, "number"),
        ({"citations": [9]}, "object"),
        ({"citations": ["a"] * 6}, "object"),
        ({"extra": "private-value"}, "object"),
    ],
)
def test_citation_contract_rejects_invalid_shape(monkeypatch, value, kind):
    raw = json.dumps({"choices": [{"message": {"content": json.dumps(value)}}]})
    monkeypatch.setattr(drafts, "provider_completion", lambda *_: raw)
    detail = {}
    with pytest.raises(ValueError):
        drafts.select_sources("", {}, [], detail)
    assert (detail["stage"], detail["top_level_json_type"]) == ("citation_schema", kind)
    assert "private-value" not in json.dumps(detail)


def test_gemini_citation_schema_and_parser_agree(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", drafts.GEMINI_BASE + "/")
    passages = [{"citation": key, "passage": "fixture", "metadata": {}} for key in ("a", "b", "c")]
    request = drafts.selection_request("fixture", "question", {}, passages)
    fmt = request["response_format"]
    schema = fmt["json_schema"]["schema"]
    assert fmt["type"] == "json_schema" and schema["type"] == "object"
    assert schema["required"] == ["citations"] and schema["additionalProperties"] is False
    assert schema["properties"]["citations"]["items"] == {"type": "string", "enum": ["a", "b", "c"]}
    for ids, expected, rejected in [([], [], 0), (["b", "a"], ["b", "a"], 0), (["unknown"], [], 1)]:
        raw = json.dumps({"choices": [{"message": {"content": json.dumps({"citations": ids})}}]})
        monkeypatch.setattr(drafts, "provider_completion", lambda *_, raw=raw: raw)
        chosen, count = drafts.select_sources("", request, passages)
        assert [row["citation"] for row in chosen] == expected and count == rejected


def test_parent_only_selects_explicit_failures(tmp_path):
    metadata = dict.fromkeys(
        ("label_digest", "corpus", "endpoint", "model", "encoder", "revision", "top_k", "prompt"), "fixed"
    )
    (tmp_path / "run.json").write_text(json.dumps(metadata))
    traces = [{"id": str(i), "status": s} for i, s in enumerate(["answered", "failed", "not found"])]
    (tmp_path / "traces.json").write_text(json.dumps(traces))
    questions = [{"id": r["id"]} for r in traces]
    assert failed_selection(tmp_path, metadata, questions) == [questions[1]]
    with pytest.raises(ValueError, match="differs"):
        failed_selection(tmp_path, {**metadata, "corpus": "changed"}, questions)
    (tmp_path / "run.json").write_text(json.dumps({**metadata, "selected_ids": ["1", "2"]}))
    (tmp_path / "traces.json").write_text(json.dumps(traces[1:]))
    assert failed_selection(tmp_path, metadata, questions) == [questions[1]]
    (tmp_path / "traces.json").write_text(json.dumps(traces[1:2]))
    with pytest.raises(ValueError, match="selection"):
        failed_selection(tmp_path, metadata, questions)


@pytest.mark.parametrize(
    ("responses", "waits", "success"),
    [
        (["2", None, "ok"], [2, 120], True),
        ([None, None, None], [60, 120], False),
        (["181"], [], False),
        (["bad-json"], [], False),
    ],
)
def test_benchmark_transport_retry(monkeypatch, responses, waits, success):
    items = iter(responses)

    def provider(_endpoint, _body, detail):
        value = next(items)
        if value == "ok":
            return json.dumps({"choices": [{"message": {"content": '{"citations":[]}'}}]})
        if value == "bad-json":
            return b"invalid"
        detail.update(stage="provider_http", http_status=503)
        raise ProviderUnavailable(value)

    sleeps = []
    monkeypatch.setattr(drafts, "provider_completion", provider)
    monkeypatch.setattr(evaluate_retrieval.time, "sleep", sleeps.append)
    diag = {"arm": "baseline"}
    body = drafts.selection_request("synthetic", "question", {}, [])
    if success:
        assert evaluate_retrieval.benchmark_select("", body, [], diag) == ([], 0)
    else:
        with pytest.raises(ValueError):
            evaluate_retrieval.benchmark_select("", body, [], diag)
    assert sleeps == waits
    assert [x["wait_seconds"] for x in diag["attempts"]] == [*waits, 0]


def test_answer_review_requires_both_emitted_supported_passages():
    check = evaluate_retrieval.check_selected_answer
    sources = {k: ({"sha256": k, "location": "page 1"}, k) for k in ["act", "notice", "extra"]}
    q = {"id": "sample", "required_labels": ["act/page 1", "notice/page 1"]}
    review = {"support": {"act": "filing provision", "notice": "commencement scope"}}
    trace = {
        "status": "answered",
        "retrieved": [{"citation": k} for k in sources],
        "claims": [{"citation": "act", "text": "act"}],
    }
    assert not check(trace, q, sources, review)["passed"]
    trace["claims"].append({"citation": "notice", "text": "notice"})
    assert check(trace, q, sources, review)["passed"]
    trace["claims"][0]["text"] = "altered"
    assert not check(trace, q, sources, review)["passed"]
