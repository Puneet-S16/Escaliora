import json
import shutil
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.extraction import extract_page
from app.inference import ModelUnavailable, destination, infer, mask, request_body


def test_mask_before_every_provider_call():
    for identifier in (
        "ABCDE1234F",
        "1234-5678-9012",
        "4111 1111 1111 1111",
        "00910098765432",
        "Aadhaar 12O4 5678 9012",
        "Bank account: 1O23X45",
    ):
        assert mask(identifier) == "[MASKED]"
    assert mask("Paid 123.45 on 2026-01-01") == "Paid 123.45 on 2026-01-01"


def test_refuse_remote_destination_in_local_mode(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "local")
    monkeypatch.setenv("LLM_MODEL", "test")
    monkeypatch.setenv("LLM_BASE_URL", "https://model.example/v1")
    with pytest.raises(ModelUnavailable):
        destination()


def test_provider_http_and_source_validation():
    source = "Document 1, page 1"
    fact = {"value": "25.00", "quote": "Paid 25.00", "source": source, "confidence": 0.9}
    result = {
        "category": "other",
        "summaries": {source: "Receipt."},
        "fields": {"amount_paid": fact},
        "missing_evidence": [],
    }
    body = request_body("test", {source: "Paid 25.00\n4111-1111-1111-1111"})

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert payload == body and "4111" not in str(payload)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": json.dumps(result)}}]}).encode())

        def log_message(self, *_args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
            assert infer(endpoint, body).fields["amount_paid"].value == "25.00"
            fact["quote"] = "Unrelated source"
            with pytest.raises(ModelUnavailable):
                infer(endpoint, body)
        finally:
            server.shutdown()
            worker.join()


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract is supplied by the Docker runtime")
def test_real_ocr_on_independent_receipt(tmp_path):
    path = tmp_path / "receipt.png"
    image = Image.new("RGB", (900, 240), "white")
    ImageDraw.Draw(image).text(
        (40, 60), "Payment receipt 725", fill="black", font=ImageFont.load_default(size=50)
    )
    image.save(path)
    text, method = extract_page(path, "image/png", 1)
    assert method == "ocr" and "725" in text


@pytest.mark.parametrize(
    "raw,stage",
    [
        (b"not json", "envelope_json"),
        (b'{"choices":[]}', "completion_envelope"),
        (b'{"choices":[{"message":{"content":"{oops"}}]}', "content_json"),
        (b'{"choices":[{"message":{"content":"{}"}}]}', "schema_validation"),
    ],
)
def test_smoke_parser_failure_stages(raw, stage):
    from app.inference import parse_analysis

    diagnostic = {}
    with pytest.raises(ModelUnavailable, match=stage):
        parse_analysis(raw, {"Document 1, page 1": "Receipt"}, diagnostic)
    assert diagnostic["stage"] == stage
    if stage == "schema_validation":
        assert {"field": "fields", "rule": "missing"} in diagnostic["rejections"]


def test_smoke_records_rejected_synthetic_quote_without_credentials(monkeypatch):
    from app.inference import parse_analysis

    source = "Document 1, page 1"
    monkeypatch.setenv("LLM_API_KEY", "private-test-key")
    fact = {"value": "25.00 INR", "quote": "Paid 25.00 INR", "source": source, "confidence": 1}
    content = {
        "category": "damaged_product",
        "fields": {"amount_paid": fact},
        "missing_evidence": [],
        "summaries": {source: "private-test-key"},
    }
    raw = json.dumps({"choices": [{"message": {"content": json.dumps(content)}}]}).encode()
    diagnostic = {}
    with pytest.raises(ModelUnavailable, match="evidence_validation") as caught:
        parse_analysis(raw, {source: "I paid 25.00 INR"}, diagnostic)
    assert "Paid 25" not in str(caught.value)
    assert "private-test-key" not in json.dumps(diagnostic)
    assert diagnostic["rejections"] == [
        {
            "field": "amount_paid",
            "rules": ["quote_not_verbatim_in_source", "expected_decimal_amount"],
            "value": "25.00 INR",
            "source": source,
            "quote": "Paid 25.00 INR",
        }
    ]


@pytest.mark.parametrize(
    "status,reason,stage",
    [
        (400, "API_KEY_INVALID", "authentication_or_permission"),
        (403, "", "authentication_or_permission"),
        (404, "", "model_or_endpoint"),
        (502, "", "provider_http"),
        (429, "", "rate_limit"),
    ],
)
def test_http_diagnostics(monkeypatch, status, reason, stage):
    from io import BytesIO
    from unittest.mock import Mock
    from urllib.error import HTTPError

    error = HTTPError(
        "https://example.invalid", status, "error", {}, BytesIO((reason + " private-test-key").encode())
    )
    opener = Mock()
    opener.open.side_effect = error
    monkeypatch.setattr("app.inference.build_opener", lambda *_: opener)
    diagnostic = {}
    with pytest.raises(ModelUnavailable) as caught:
        infer("https://example.invalid", {}, diagnostic=diagnostic)
    assert diagnostic == {"stage": stage, "http_status": status}
    assert "private-test-key" not in str(caught.value)


def test_conflicting_quoted_values_require_abstention():
    from app.inference import parse_analysis

    docs = {
        "Document 1, page 1": "Purchase date: 2024-02-03\nSeller: Shop",
        "Document 2, page 1": "Purchase date: 2024-02-05\nSeller: Shop",
    }

    def fact(value, quote):
        return {"value": value, "source": "Document 1, page 1", "quote": quote, "confidence": 1}

    content = {
        "category": "other",
        "summaries": dict.fromkeys(docs, "Record"),
        "missing_evidence": [],
        "fields": {
            "purchase_date": fact("2024-02-03", "Purchase date: 2024-02-03"),
            "provider_name": fact("Shop", "Seller: Shop"),
        },
    }
    raw = json.dumps({"choices": [{"message": {"content": json.dumps(content)}}]}).encode()
    result = parse_analysis(raw, docs)
    assert result.fields["purchase_date"] is None
    assert result.fields["provider_name"].value == "Shop"
