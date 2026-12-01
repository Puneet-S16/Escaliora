"""Evaluate the hash-pinned synthetic corpus through the application provider interface."""

import argparse
import base64
import hashlib
import json
import math
import os
import sqlite3
import subprocess
import time
from contextlib import closing
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont

from app.evidence_formats import PARSER_ERRORS, PDF, inspect_evidence, pdf_executor, render_preview
from app.extraction import OCRUnavailable, PageReading, pdf_text, read_page
from app.identifier_review import review_identifiers
from app.inference import (
    GEMINI_BASE,
    ModelUnavailable,
    ProviderUnavailable,
    RateLimited,
    destination,
    infer,
    provider_completion,
    request_body,
)

MANIFEST = "7387536fa7aedf76dc6d8d31926aa572649fe44deada3b5ec9a3b29cb7843058"
PRE_503_IMPLEMENTATION = "0d42c9ba0a8ba8cf5eebc8472aef39fb2acc2a9ef9e06859a49844ce83717b5a"
RETRY_IMPLEMENTATION = "6eff06b0b4f7457b4fafeee414435a1f203b57e699e71b65cdfedfb7a5c0b0e1"
MAX_ATTEMPTS = 3
MAX_DELAY = 180
SMOKE_SOURCE = "Document 1, page 1"


def retry_implementation_matches():
    signature = hashlib.sha256()
    for filename in (
        "inference.py",
        "identifier_review.py",
        "extraction.py",
        "evidence_formats.py",
        "evaluate.py",
    ):
        content = Path(__file__).with_name(filename).read_bytes()
        if filename == "evaluate.py":
            content = content.replace(RETRY_IMPLEMENTATION.encode(), b"RETRY_HASH_PLACEHOLDER", 1)
        signature.update(content)
    return signature.hexdigest() == RETRY_IMPLEMENTATION


def retry_after_seconds(header):
    if header:
        if header.strip().isdigit():
            return float(header)
        try:
            return max(0, math.ceil(parsedate_to_datetime(header).timestamp() - time.time()))
        except (ValueError, OSError, OverflowError, TypeError):
            pass
    return None


def benchmark_infer(endpoint, body, *, diagnostic=None, pace=None, trace=None, images=None):
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            if trace is not None:
                trace["attempts"] = attempt
            if pace:
                pace()
            if trace is None and not images:
                return infer(endpoint, body, diagnostic=diagnostic)
            metrics = {"attempt": attempt, "wait_seconds": 0}
            started = time.monotonic()
            try:
                result = infer(endpoint, body, diagnostic=diagnostic, metrics=metrics, synthetic_images=images)
                metrics["status"] = 200
                return result
            except ModelUnavailable:
                metrics["status"] = (diagnostic or {}).get("http_status")
                raise
            finally:
                if trace is not None:
                    metrics["seconds"] = round(time.monotonic() - started, 3)
                    trace.setdefault("requests", []).append(metrics)
        except (RateLimited, ProviderUnavailable) as error:
            hint = retry_after_seconds(error.retry_after)
            delay = hint if hint is not None else 30 * 2**attempt
            if trace is not None:
                trace.setdefault(
                    "rate_limits" if isinstance(error, RateLimited) else "service_unavailable", []
                ).append({"attempt": attempt, "delay_seconds": delay})
                metrics.update(
                    status=429 if isinstance(error, RateLimited) else 503,
                    retry_after_present=bool(error.retry_after),
                    retry_after_seconds=hint,
                    wait_seconds=delay if attempt < MAX_ATTEMPTS and delay <= MAX_DELAY else 0,
                )
            if attempt == MAX_ATTEMPTS or delay > MAX_DELAY:
                raise
            time.sleep(delay)


def verify_smoke(endpoint, model, diagnostic, pace=None, *, vision=False):
    receipt = "Synthetic receipt. I paid 25.00 INR for a mug. The mug arrived broken."
    images = None
    if vision:
        canvas = Image.new("RGB", (1250, 140), "white")
        ImageDraw.Draw(canvas).text((20, 35), receipt, fill="black", font=ImageFont.load_default(size=30))
        stream = BytesIO()
        canvas.save(stream, format="PNG")
        images = {SMOKE_SOURCE: png_url(stream.getvalue())}
    body = request_body(model, {SMOKE_SOURCE: "" if vision else receipt})
    trace = {}
    try:
        result = benchmark_infer(endpoint, body, diagnostic=diagnostic, pace=pace, images=images, trace=trace)
    finally:
        diagnostic["attempt_summary"] = trace
    amount = result.fields.get("amount_paid")
    if (
        result.category != "damaged_product"
        or not amount
        or amount.value != "25.00"
        or amount.quote not in receipt
    ):
        diagnostic.update(
            stage="smoke_expectation", expected_category="damaged_product", expected_amount="25.00"
        )
        raise ModelUnavailable("Synthetic smoke failed the category or amount check.")


def compare_probes(endpoint, model, pace):
    image = Image.new("RGB", (160, 70), "white")
    ImageDraw.Draw(image).text((12, 10), "MUG", fill="black", font=ImageFont.load_default(size=36))
    stream = BytesIO()
    image.save(stream, "PNG")
    results = {}
    for mode, part in (
        ("text", {"type": "text", "text": "MUG"}),
        ("image", {"type": "image_url", "image_url": {"url": png_url(stream.getvalue())}}),
    ):
        diagnostic = {}
        pace()
        try:
            raw = provider_completion(
                endpoint,
                {
                    "model": model,
                    "temperature": 0,
                    "messages": [
                        {
                            "role": "user",
                            "content": [{"type": "text", "text": "Repeat only the supplied word."}, part],
                        }
                    ],
                },
                diagnostic,
            )
            diagnostic["http_status"] = 200
            diagnostic["matched"] = json.loads(raw)["choices"][0]["message"]["content"].strip() == "MUG"
        except (ModelUnavailable, ValueError, IndexError, KeyError, TypeError, AttributeError):
            diagnostic["matched"] = False
        results[mode] = diagnostic
    return results


def png_url(pixels):
    return "data:image/png;base64," + base64.b64encode(pixels).decode("ascii")


def predict(endpoint, model, corpus, fixture, pace=None, trace=None, *, vision=False):
    images = {}
    sources = {}
    locations = {}
    readings = {}
    for index, item in enumerate(fixture["evidence"], 1):
        path = corpus / fixture["id"] / item["filename"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("Synthetic evidence hash mismatch.")
        fmt = inspect_evidence(path, path.suffix)
        for page in range(1, fmt.pages + 1):
            key = f"Document {index}, page {page}"
            native_pdf = None
            if vision and fmt.mime_type == PDF:
                native_pdf = pdf_executor.submit(pdf_text, path, page).result()
            if vision and (fmt.mime_type.startswith("image/") or native_pdf == ""):
                pixels, mime = render_preview(path, fmt.mime_type, page)
                if mime != "image/png":
                    raise ValueError("Expected a raster page.")
                images[key] = png_url(pixels)
                sources[key] = ""
                locations[key] = (path.name, page)
                continue
            reading = (
                PageReading(native_pdf) if native_pdf is not None else read_page(path, fmt.mime_type, page)
            )
            readings[key] = reading
            sources[key] = reading.text
            if trace is not None and reading.original_ocr is not None:
                trace.setdefault("ocr_pages", []).append(
                    {
                        "filename": path.name,
                        "sha256": item["sha256"],
                        "page": page,
                        "raw_ocr": reading.original_ocr,
                        "processed_ocr": reading.text,
                    }
                )
            locations[key] = (path.name, page)
    result = benchmark_infer(endpoint, request_body(model, sources), pace=pace, trace=trace, images=images)
    # Image quotes require independent visual review. They never enter the app.
    for key in images:
        readings[key] = PageReading(
            "\n".join(fact.quote for fact in result.fields.values() if fact and fact.source == key)
        )
    issues = review_identifiers(result, readings, {name for name, _ in locations.values()})
    if trace is not None:
        trace["uncertain"] = {
            field: {
                "reason": reason,
                "quote": result.fields[field].quote,
                "source": locations[result.fields[field].source],
            }
            for field, reason in issues.items()
        }
    facts = {}
    for name, fact in result.fields.items():
        if fact and name not in issues:
            filename, page = locations[fact.source]
            facts[name] = {"value": fact.value, "filename": filename, "location": f"Page {page}: {fact.quote}"}
    return {"category": result.category, "fields": facts}


def save(path, data):
    staging = path.with_suffix(".tmp")
    staging.write_text(json.dumps(data, indent=2), encoding="utf-8")
    staging.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--vision", action="store_true")
    parser.add_argument("--smoke-only", action="store_true")
    parser.add_argument("--run-id", help="New run directory name under corpus/runs")
    parser.add_argument("--resume", help="Resume an existing run ID, skipping successful cases")
    parser.add_argument("--cases", nargs="+", help="Only process these fixture IDs this invocation")
    parser.add_argument("--interval", type=float, default=15, help="Minimum seconds between request starts")
    parser.add_argument(
        "--pending-from", type=Path, help="Select failed or unattempted IDs from a prior run directory"
    )
    args = parser.parse_args()
    if args.run_id and args.resume:
        parser.error("Choose a new run or a resume ID.")
    if not math.isfinite(args.interval) or not 0 <= args.interval <= 3600:
        parser.error("Invalid pacing interval.")
    manifest = (args.corpus / "labels.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != MANIFEST:
        parser.error("Expected the frozen Phase 3 synthetic corpus.")
    fixtures = json.loads(manifest)["fixtures"]
    ids = {f["id"] for f in fixtures}
    selected = set(args.cases or ids)
    if not selected <= ids:
        parser.error("Unknown fixture ID.")
    if args.pending_from:
        parent = json.loads((args.pending_from / "run.json").read_bytes())
        if parent["manifest_sha256"] != MANIFEST:
            parser.error("Prior run used a different corpus.")
        prior = json.loads((args.pending_from / "predictions.json").read_bytes())
        selected -= {case for case, result in prior.items() if result is not None}
    run_id = args.resume or args.run_id or uuid4().hex
    if not run_id.isascii() or not all(c.isalnum() or c in "-_" for c in run_id):
        parser.error("Use letters, digits, underscores or hyphens for a run ID.")
    out = args.corpus if args.smoke_only else args.corpus / "runs" / run_id
    if not args.smoke_only:
        if args.resume and not (out / "run.json").is_file():
            parser.error("Resume ID has no checkpoint.")
        if not args.resume:
            if out.exists():
                parser.error("Run ID already exists. Use --resume or choose a new ID.")
            out.mkdir(parents=True, exist_ok=False)
    # SQLite releases the writer lock even if the command is interrupted.
    with closing(sqlite3.connect(out / ".writer.sqlite", timeout=0)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            parser.error("Another evaluator is writing this run or the run directory is unavailable.")
        execute(args, parser, fixtures, ids, selected, out, run_id)


def execute(args, parser, fixtures, ids, selected, out, run_id):
    next_request = 0.0

    def pace():
        nonlocal next_request
        delay = next_request - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        next_request = time.monotonic() + args.interval

    vision = args.vision
    diagnostic = {}
    try:
        endpoint, model = destination()
        if endpoint == GEMINI_BASE + "/chat/completions":
            if not os.getenv("LLM_API_KEY", "").strip():
                parser.error("Set LLM_API_KEY locally before verifying Gemini access.")
        elif urlsplit(endpoint).hostname not in {
            "localhost",
            "127.0.0.1",
            "::1",
            "host.docker.internal",
            "ollama",
        }:
            parser.error("Unsupported benchmark endpoint.")
        if vision and (endpoint != GEMINI_BASE + "/chat/completions" or model != "gemini-3.5-flash-lite"):
            parser.error("Vision comparison requires Gemini 3.5 Flash-Lite.")
        if not args.smoke_only:
            version = subprocess.check_output(["tesseract", "--version"], text=True).splitlines()[0]
            signature = hashlib.sha256()
            for file in (
                "inference.py",
                "identifier_review.py",
                "extraction.py",
                "evidence_formats.py",
                "evaluate.py",
            ):
                signature.update(Path(__file__).with_name(file).read_bytes())
            config = {
                "model": model,
                "mode": "vision" if vision else "ocr",
                "endpoint": endpoint,
                "ocr": version,
                "temperature": 0,
                "language": os.getenv("LOCAL_OCR_LANGUAGE", "eng"),
                "manifest_sha256": MANIFEST,
                "implementation_sha256": signature.hexdigest(),
                "interval_seconds": args.interval,
                "max_attempts": MAX_ATTEMPTS,
                "max_retry_delay_seconds": MAX_DELAY,
                "timeout_seconds": int(os.getenv("LLM_TIMEOUT_SECONDS", "60")),
            }
            if args.resume:
                state = json.loads((out / "run.json").read_bytes())
                differences = {key for key, value in config.items() if state.get(key) != value}
                previous = state.get("implementation_sha256")
                if (
                    differences == {"implementation_sha256"}
                    and previous
                    in {
                        PRE_503_IMPLEMENTATION,
                        "eed39d4b2097cffd43c24fde4b40d26ef95716424798d8ad1ab2eff2d0e8d1ae",
                    }
                    and retry_implementation_matches()
                ):
                    state.setdefault("implementation_transitions", []).append(
                        {
                            "from": previous,
                            "to": config["implementation_sha256"],
                            "reason": "Transport retry and smoke diagnostics only",
                        }
                    )
                    state["implementation_sha256"] = config["implementation_sha256"]
                    differences.clear()
                if differences:
                    parser.error("Run configuration has changed. Start a distinct run.")
            else:
                state = dict(
                    config, run_id=run_id, predictions={}, failed_cases=[], complete=False, invocations=[]
                )
            predictions = state["predictions"]
            selected -= {case for case, result in predictions.items() if result is not None}
            save(out / "predictions.json", predictions)
            if not selected and args.resume:
                print("Selected cases already succeeded.")
                return
            state["invocations"].append(
                {"started_at": datetime.now(UTC).isoformat(), "selected": sorted(selected)}
            )
            save(out / "run.json", state)
        if vision:
            save(
                out / "probe-comparison.json", {"model": model, "probes": compare_probes(endpoint, model, pace)}
            )
            verify_smoke(endpoint, model, diagnostic, pace, vision=True)
        else:
            verify_smoke(endpoint, model, diagnostic, pace)
    except ModelUnavailable as error:
        save(out / "smoke.json", {"passed": False, "error": str(error), "diagnostic": diagnostic})
        parser.error(str(error))
    save(out / "smoke.json", {"passed": True, "model": model, "diagnostic": diagnostic})
    if args.smoke_only:
        print("Synthetic smoke passed.")
        return
    failures = {f["id"]: f for f in state["failed_cases"]}
    blocked = False
    for fixture in fixtures:
        case = fixture["id"]
        if case not in selected:
            continue
        trace = {"id": case, "attempts": 0}
        started = time.monotonic()
        failure = None
        try:
            if blocked:
                failure = "Unattempted after the provider rate limit persisted."
            else:
                if vision:
                    predictions[case] = predict(endpoint, model, args.corpus, fixture, pace, trace, vision=True)
                else:
                    predictions[case] = predict(endpoint, model, args.corpus, fixture, pace, trace)
        except RateLimited:
            failure = "Rate limit exceeded retry budget."
            blocked = True
        except ModelUnavailable as error:
            failure = str(error)
        except (OSError, OCRUnavailable, *PARSER_ERRORS):
            failure = "Evidence integrity, parsing or extraction failed."
        if failure:
            predictions[case] = None
            failures[case] = {"id": case, "reason": failure}
        else:
            failures.pop(case, None)
        trace["wall_seconds"] = round(time.monotonic() - started, 3)
        trace["outcome"] = failure or "success"
        state["invocations"][-1].setdefault("cases", []).append(trace)
        state["failed_cases"] = list(failures.values())
        state["complete"] = set(predictions) == ids
        save(out / "run.json", state)
        save(out / "predictions.json", predictions)
    print(f"Run {run_id}: {len(predictions)} cases accounted for, {len(failures)} failed or unattempted.")


if __name__ == "__main__":
    main()
