"""Bundle only the hash-verified public source documents required by the indexer."""

import argparse
import hashlib
import json
import tarfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = args.source_dir / "source-review.json"
    rows = json.loads(report.read_text(encoding="utf-8"))
    catalog = json.loads(
        (Path(__file__).resolve().parents[1] / "backend/app/phase5-sources.json").read_text(encoding="utf-8")
    )
    if [(r["title"], r["url"]) for r in rows] != [(r["title"], r["url"]) for r in catalog]:
        parser.error("Unexpected public source catalog.")
    names = ["selection.json", "source-review.json"]
    for r in rows:
        name = r["file"]
        if name not in {r["sha256"] + ".pdf", r["sha256"] + ".html"} or Path(name).name != name:
            parser.error("Unexpected public source filename.")
        with (args.source_dir / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != r["sha256"]:
                parser.error("Public source hash mismatch.")
        names.append(name)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with tarfile.open(args.output, "x:gz") as tar:
        for name in names:
            tar.add(args.source_dir / name, arcname=name)
    print(f"Packed {len(rows)} verified public artifacts and their review files.")


if __name__ == "__main__":
    main()
