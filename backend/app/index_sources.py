"""Index a pending, selected set of official passages. Activation is a separate in-app action."""

import argparse
import json
from pathlib import Path

from sqlalchemy import create_engine, text

from app.config import database_url
from app.prepare_source_review import inventory_from_report
from app.retrieval import MODEL, REVISION, digest, embeddings


def select_passages(report, selection):
    # Regenerate the inventory from hash-checked artifacts rather than trusting edited passage text.
    rows = inventory_from_report(report)
    allowed = json.loads(Path(__file__).with_name("phase5-sources.json").read_text(encoding="utf-8"))
    if [(r["title"], r["url"]) for r in rows] != [(r["title"], r["url"]) for r in allowed]:
        raise ValueError("Source catalog differs from the official candidate list")
    selected = {}
    documents = []
    for row in rows:
        if row["status"] == "unavailable":
            continue
        choice = selection.get(row["sha256"])
        if choice is None:
            continue
        ids = set(choice.get("citations", []))
        groups = choice.get("groups", [])
        version = choice["version"].strip()
        if not (ids or groups) or not version:
            raise ValueError("Specify the version and applicable passages for each included document")
        header = {key: row[key] for key in ["title", "url", "sha256", "retrieved_at"]}
        header.update(version=version, applicability=choice["applicability"])
        for passage in row["passages"]:
            if passage["citation"] in ids:
                selected[passage["citation"]] = (dict(header, location=passage["location"]), passage["text"])
        if ids - {p["citation"] for p in row["passages"]}:
            raise ValueError("Unknown citation in source selection")
        lookup = {p["citation"]: p for p in row["passages"]}
        for group in groups:
            members = [lookup[key] for key in group["members"]]
            if not members or len({m["location"] for m in members}) != 1:
                raise ValueError("Each excerpt must reference a single source page or heading")
            key = digest(group)
            meta = dict(header, location=members[0]["location"], section=group["section"])
            selected[key] = (meta, " ".join(m["text"] for m in members))
        documents.append({**header, "citations": sorted(ids), "groups": groups})
    if not selected or set(selection) != {d["sha256"] for d in documents}:
        raise ValueError("Empty selection or unknown source version")
    return {"model": MODEL, "revision": REVISION, "documents": documents}, selected


def index(report, selection, engine):
    manifest, selected = select_passages(report, selection)
    corpus = digest(manifest)
    with engine.begin() as db:
        inserted = db.scalar(
            text("""
            INSERT INTO source_corpora VALUES (:digest, CAST(:manifest AS jsonb), now())
            ON CONFLICT DO NOTHING RETURNING digest
        """),
            {"digest": corpus, "manifest": json.dumps(manifest)},
        )
        if inserted:
            items = list(selected.items())
            for start in range(0, len(items), 64):
                batch = items[start : start + 64]
                vectors = embeddings(
                    [
                        f"{meta['title']} {meta.get('section', '')} {meta['location']}\n{p}"
                        for _, (meta, p) in batch
                    ]
                )
                for (citation, (meta, passage)), vector in zip(batch, vectors, strict=True):
                    db.execute(
                        text("""
                        INSERT INTO source_chunks VALUES
                        (:corpus, :citation, CAST(:meta AS jsonb), :passage, CAST(:vector AS vector))
                    """),
                        {
                            "corpus": corpus,
                            "citation": citation,
                            "meta": json.dumps(meta),
                            "passage": passage,
                            "vector": json.dumps(vector, allow_nan=False),
                        },
                    )
    return corpus


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("selection", type=Path)
    args = parser.parse_args()
    print(
        index(
            args.report, json.loads(args.selection.read_text(encoding="utf-8")), create_engine(database_url())
        )
    )
