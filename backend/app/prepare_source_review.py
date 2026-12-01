"""Build a passage inventory beside a complete official source staging report."""

import argparse
import json
import re
from dataclasses import asdict
from pathlib import Path

from app.legal_sources import passages


def inventory_from_report(report: Path):
    entries = json.loads(report.read_text(encoding="utf-8"))
    if not entries:
        raise ValueError("Empty source report")
    inventory = []
    for entry in entries:
        if entry["status"] == "unavailable":
            inventory.append({**entry, "pages_without_text": [], "passages": []})
            continue
        if entry["status"] != "pending_review":
            raise ValueError("Unknown source status")
        digest = entry["sha256"]
        filename = entry["file"]
        if not re.fullmatch("[0-9a-f]{64}", digest) or filename not in {digest + ".pdf", digest + ".html"}:
            raise ValueError("Unexpected staged filename")
        records, missing = passages(report.parent / filename, digest)
        inventory.append(
            {
                **entry,
                "pages_without_text": missing,
                "passages": [{**asdict(row), "citation": row.citation} for row in records],
            }
        )
    return inventory


def prepare(report: Path):
    inventory = inventory_from_report(report)
    target = report.with_name("passages-for-review.json")
    target.write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    try:
        print(prepare(parser.parse_args().report))
    except (ValueError, OSError) as error:
        parser.exit(1, f"Source review preparation failed: {error}\n")
