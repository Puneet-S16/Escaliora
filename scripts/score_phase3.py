"""Score Phase 3 predictions against the frozen synthetic labels."""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

CRITICAL = {"amount_paid", "purchase_date", "complaint_date", "order_reference", "company_reference"}
NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Suggestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    value: NonBlank
    filename: NonBlank
    location: NonBlank


class Prediction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    category: NonBlank | None = None
    fields: dict[str, Suggestion | None] = Field(default_factory=dict)


def normalize(field: str, value: str):
    compact = unicodedata.normalize("NFKC", value).strip()
    if field in {"purchase_date", "complaint_date"}:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", compact):
            return None
        try:
            return date.fromisoformat(compact).isoformat()
        except ValueError:
            return None
    if field == "amount_paid":
        compact = re.sub(r"^(?:INR|₹)\s*", "", compact, flags=re.IGNORECASE).replace(",", "")
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", compact):
            return None
        try:
            return Decimal(compact).quantize(Decimal("0.01"))
        except InvalidOperation:
            return None
    if field in {"company_reference", "order_reference", "seller_contact"}:
        return compact.casefold()
    return " ".join(compact.split()).casefold()


def ratio(correct: int, total: int) -> dict:
    return {
        "correct": correct,
        "total": total,
        "percent": round(100 * correct / total, 2) if total else None,
    }


def passes(correct: int, total: int, threshold: int) -> bool:
    return total > 0 and correct * 100 >= threshold * total


def score(fixtures: list[dict], responses: dict) -> dict:
    fields = set(fixtures[0]["fields"])
    categories = {fixture["category"] for fixture in fixtures}
    per_field = defaultdict(Counter)
    confusion = defaultdict(Counter)
    classification_correct = 0
    ocr_correct = ocr_total = failed = abstained = absent = fabricated = invalid_suggestions = 0
    for fixture in fixtures:
        raw = responses.get(fixture["id"])
        values = raw.get("fields", {}) if isinstance(raw, dict) else {}
        for field in CRITICAL:
            annotated = fixture["fields"][field]
            candidate = values.get(field) if isinstance(values, dict) else None
            if annotated["state"] != "present" and isinstance(candidate, dict) and candidate.get("value"):
                fabricated += 1
        try:
            prediction = Prediction.model_validate(raw)
        except ValidationError:
            prediction = None
        valid_names = {item["filename"] for item in fixture["evidence"]}
        if prediction:
            invalid_suggestions += sum(
                1
                for field, candidate in prediction.fields.items()
                if candidate
                and (
                    field not in fields
                    or candidate.filename not in valid_names
                    or normalize(field, candidate.value) is None
                )
            )
        else:
            failed += 1
            if isinstance(values, dict):
                for field, raw_suggestion in values.items():
                    if raw_suggestion is None:
                        continue
                    try:
                        parsed = Suggestion.model_validate(raw_suggestion)
                    except ValidationError:
                        invalid_suggestions += 1
                        continue
                    if (
                        field not in fields
                        or parsed.filename not in valid_names
                        or normalize(field, parsed.value) is None
                    ):
                        invalid_suggestions += 1
        chosen = (
            prediction.category if prediction and prediction.category in categories else "(missing or unknown)"
        )
        expected = fixture["category"]
        confusion[expected][chosen] += 1
        correct = chosen == expected
        classification_correct += correct
        if any(item["requires_ocr"] for item in fixture["evidence"]):
            ocr_total += 1
            ocr_correct += correct
        for field, label in fixture["fields"].items():
            suggestion = prediction.fields.get(field) if prediction else None
            counts = per_field[field]
            if label["state"] == "present":
                counts["present"] += 1
                if (
                    suggestion is not None
                    and suggestion.filename in label["sources"]
                    and normalize(field, suggestion.value) == normalize(field, label["value"])
                ):
                    counts["correct"] += 1
            else:
                counts[label["state"]] += 1
                absent += 1
                if prediction is not None and suggestion is None:
                    counts["abstained"] += 1
                    abstained += 1

    field_results = {}
    for field, counts in sorted(per_field.items()):
        threshold = 95 if field in CRITICAL else 85
        field_results[field] = {
            "exact_match": ratio(counts["correct"], counts["present"]),
            "missing_or_conflicting_abstention": ratio(
                counts["abstained"], counts["missing"] + counts["conflicting"]
            ),
            "missing": counts["missing"],
            "conflicting": counts["conflicting"],
            "threshold": threshold,
            "passed": passes(counts["correct"], counts["present"], threshold),
        }
    gates = {
        "classification": passes(classification_correct, len(fixtures), 90),
        "per_field": all(value["passed"] for value in field_results.values()),
        "abstention": passes(abstained, absent, 98),
        "no_fabricated_critical_values": fabricated == 0,
        "valid_suggestions": invalid_suggestions == 0,
    }
    return {
        "passed": all(gates.values()),
        "gates": gates,
        "classification": ratio(classification_correct, len(fixtures)),
        "ocr_classification": ratio(ocr_correct, ocr_total),
        "confusion": confusion,
        "fields": field_results,
        "abstention": ratio(abstained, absent),
        "fabricated_critical_values": fabricated,
        "invalid_suggestions": invalid_suggestions,
        "failed_or_invalid_responses": failed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument(
        "--selection-from", type=Path, help="Score precisely the cases selected in a reference run.json"
    )
    args = parser.parse_args()
    manifest = args.labels.read_bytes()
    labels = json.loads(manifest)
    if labels.get("version") != "phase3-v1" or labels.get("synthetic") is not True:
        parser.error("expected the phase3-v1 synthetic label manifest")
    responses = json.loads(args.predictions.read_bytes())
    if not isinstance(responses, dict):
        parser.error("predictions must be a JSON object keyed by fixture ID")
    fixtures = labels["fixtures"]
    if args.selection_from:
        reference = json.loads(args.selection_from.read_bytes())
        if reference["manifest_sha256"] != hashlib.sha256(manifest).hexdigest():
            parser.error("Reference run used a different label manifest.")
        selected = {case for invocation in reference["invocations"] for case in invocation["selected"]}
        if not selected or set(responses) != selected or not selected <= {f["id"] for f in fixtures}:
            parser.error("Predictions must account for exactly the reference selection, including failures.")
        fixtures = [fixture for fixture in fixtures if fixture["id"] in selected]
    report = score(fixtures, responses)
    if args.selection_from:
        report.update(scope="selected cases only", case_ids=sorted(selected), selection_run=reference["run_id"])
    processed = []
    for fixture in fixtures:
        try:
            Prediction.model_validate(responses.get(fixture["id"]))
        except ValidationError:
            continue
        processed.append(fixture)
    conditional = score(processed, responses) if processed else {}
    report["processed_only"] = {
        "count": len(processed),
        "classification": conditional.get("classification"),
        "fields": {k: v["exact_match"] for k, v in conditional.get("fields", {}).items()},
    }
    report["manifest_sha256"] = hashlib.sha256(manifest).hexdigest()
    report["version"] = labels["version"]
    output = json.dumps(report, indent=2) + "\n"
    if args.report:
        args.report.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
