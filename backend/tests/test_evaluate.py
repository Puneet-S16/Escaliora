import hashlib
import json
import sys
from unittest.mock import Mock

import pytest

from app import evaluate
from app.inference import GEMINI_BASE, ModelUnavailable, RateLimited, request_body


def test_rate_limit_retry_budget(monkeypatch):
    send = Mock(side_effect=[RateLimited("5"), RateLimited(None), "ok"])
    sleep = Mock()
    monkeypatch.setattr(evaluate, "infer", send)
    monkeypatch.setattr(evaluate.time, "sleep", sleep)
    assert evaluate.benchmark_infer("example", {}) == "ok"
    assert [call.args for call in sleep.call_args_list] == [(5,), (120,)]
    for header, attempts in [("0", 3), ("190", 1)]:
        send.reset_mock()
        send.side_effect = RateLimited(header)
        with pytest.raises(RateLimited):
            evaluate.benchmark_infer("example", {})
        assert send.call_count == attempts


def test_smoke_gates_hosted_batch_and_failures_are_retained(monkeypatch, tmp_path):
    manifest = json.dumps({"fixtures": [{"id": str(i)} for i in range(60)]}).encode()
    (tmp_path / "labels.json").write_bytes(manifest)
    monkeypatch.setattr(evaluate, "MANIFEST", hashlib.sha256(manifest).hexdigest())
    monkeypatch.setenv("LLM_API_KEY", "synthetic")
    monkeypatch.setenv("LLM_PROVIDER", "hosted")
    monkeypatch.setenv("LLM_BASE_URL", GEMINI_BASE + "/")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    assert request_body("test-model", {"Page 1": "synthetic"})["response_format"]["type"] == "json_schema"
    monkeypatch.setattr(sys, "argv", ["evaluate", str(tmp_path), "--run-id", "trial", "--interval", "0"])
    smoke = Mock(side_effect=ModelUnavailable("invalid synthetic response"))
    predict = Mock(
        side_effect=[ModelUnavailable("invalid"), {"category": "other", "fields": {}}, RateLimited("90")]
    )
    monkeypatch.setattr(evaluate, "verify_smoke", smoke)
    monkeypatch.setattr(evaluate, "predict", predict)
    monkeypatch.setattr(evaluate.subprocess, "check_output", lambda *a, **kw: "test OCR")
    with pytest.raises(SystemExit):
        evaluate.main()
    predict.assert_not_called()
    assert not json.loads((tmp_path / "runs/trial/smoke.json").read_text())["passed"]
    sys.argv[2] = "--resume"
    smoke.side_effect = None
    evaluate.main()
    predictions = json.loads((tmp_path / "runs/trial/predictions.json").read_text())
    run = json.loads((tmp_path / "runs/trial/run.json").read_text())
    assert run["complete"] and len(predictions) == 60 and len(run["failed_cases"]) == 59
    assert predictions["0"] is None and predictions["1"]["category"] == "other" and predictions["59"] is None
    assert predict.call_count == 3

    # Repair one previously failed ID. The successful ID in the same selection must be skipped.
    sys.argv.extend(["--cases", "0", "1"])
    predict.side_effect = None
    predict.return_value = {"category": "service_failure", "fields": {}}
    evaluate.main()
    assert predict.call_count == 4
    updated = json.loads((tmp_path / "runs/trial/predictions.json").read_text())
    assert updated["1"] == predictions["1"]
    assert updated["0"]["category"] == "service_failure"
    monkeypatch.setenv("LLM_MODEL", "different-model")
    with pytest.raises(SystemExit):
        evaluate.main()
    assert predict.call_count == 4


def test_synthetic_vision_smoke_reads_image_without_text_transcript(monkeypatch):
    import json
    from unittest.mock import MagicMock

    from app import inference

    monkeypatch.setenv("LLM_BASE_URL", GEMINI_BASE)
    endpoint = GEMINI_BASE + "/chat/completions"
    source = evaluate.SMOKE_SOURCE
    content = {
        "category": "damaged_product",
        "summaries": {source: "Broken mug"},
        "missing_evidence": [],
        "fields": {
            "amount_paid": {"value": "25.00", "quote": "I paid 25.00 INR", "source": source, "confidence": 1}
        },
    }
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value.read.return_value = json.dumps(
        {
            "choices": [{"message": {"content": json.dumps(content)}}],
            "usage": {"prompt_tokens": 123, "completion_tokens": 50, "total_tokens": 173},
        }
    ).encode()
    monkeypatch.setattr(inference, "build_opener", lambda *_: opener)
    evaluate.verify_smoke(endpoint, "gemini-3.5-flash-lite", {}, vision=True)
    body = json.loads(opener.open.call_args.args[0].data)
    parts = body["messages"][1]["content"]
    assert parts[-1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert "25.00" not in parts[0]["text"]
    metrics = {}
    inference.infer(
        endpoint,
        request_body("gemini-3.5-flash-lite", {source: ""}),
        metrics=metrics,
        synthetic_images={source: parts[-1]["image_url"]["url"]},
    )
    assert metrics["tokens"]["total_tokens"] == 173


@pytest.mark.parametrize("images", [None, {"page": "data:image/png;base64,AA=="}])
def test_503_retries_for_smoke_and_cases(monkeypatch, images):
    from app.inference import ProviderUnavailable

    sleep = Mock()
    send = Mock(side_effect=[ProviderUnavailable("7"), ProviderUnavailable(None), "ok"])
    monkeypatch.setattr(evaluate.time, "sleep", sleep)
    monkeypatch.setattr(evaluate, "infer", send)
    trace = {} if images is None else None
    assert evaluate.benchmark_infer("example", {}, trace=trace, images=images) == "ok"
    assert [call.args for call in sleep.call_args_list] == [(7,), (120,)]
    if trace is not None:
        assert len(trace["service_unavailable"]) == 2
    send.reset_mock()
    send.side_effect = ProviderUnavailable(None)
    with pytest.raises(ProviderUnavailable):
        evaluate.benchmark_infer("example", {}, trace=trace, images=images)
    assert send.call_count == 3


def test_full_vision_revision_cannot_claim_transport_only_migration():
    assert not evaluate.retry_implementation_matches()


def test_exhausted_image_smoke_records_attempt_summary(monkeypatch):
    from app.inference import ProviderUnavailable

    monkeypatch.setattr(evaluate.time, "sleep", Mock())
    monkeypatch.setattr(
        evaluate,
        "infer",
        Mock(side_effect=[ProviderUnavailable("3"), ProviderUnavailable(None), ProviderUnavailable("99")]),
    )
    diag = {}
    with pytest.raises(ProviderUnavailable):
        evaluate.verify_smoke("example", "test", diag, vision=True)
    attempts = diag["attempt_summary"]["requests"]
    assert [(a["status"], a["retry_after_seconds"], a["wait_seconds"]) for a in attempts] == [
        (503, 3, 3),
        (503, None, 120),
        (503, 99, 0),
    ]
