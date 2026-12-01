"""Prepare page-addressable passages for review from immutable staged artifacts."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from lxml import html


@dataclass(frozen=True)
class Passage:
    source_hash: str
    location: str
    ordinal: int
    text: str

    @property
    def citation(self) -> str:
        key = f"{self.source_hash}\n{self.location}\n{self.ordinal}\n{self.text}"
        return hashlib.sha256(key.encode()).hexdigest()


def passages(path: Path, digest: str) -> tuple[list[Passage], list[str]]:
    """Return candidate passages and locations needing visual transcription."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Staged source hash mismatch")
    sections = []
    if path.suffix == ".pdf":
        with pymupdf.open(stream=data, filetype="pdf") as document:
            for page in document:
                blocks = page.get_text("blocks", sort=True)
                sections.append((f"page {page.number + 1}", [b[4] for b in blocks if b[6] == 0]))
    elif path.suffix == ".html":
        tree = html.fromstring(data)
        for node in tree.xpath("//script|//style|//nav|//footer|//header"):
            node.drop_tree()
        heading = "Document"
        for node in tree.xpath("//h1|//h2|//h3|//p|//li"):
            value = node.text_content()
            if node.tag.startswith("h"):
                heading = " ".join(value.split()) or heading
            else:
                sections.append((heading, [value]))
    else:
        raise ValueError("Expected an official PDF or HTML snapshot")
    records = []
    needs_review = []
    for location, blocks in sections:
        texts = [" ".join(block.split()) for block in blocks if block.strip()]
        if not texts:
            needs_review.append(location)
        for value in texts:
            records.append(Passage(digest, location, len(records) + 1, value))
    if not records and not needs_review:
        needs_review.append("Document")
    # Keep reviewed visual transcriptions separate from the native text layer.
    supplements = json.loads(Path(__file__).with_name("source-transcriptions.json").read_text(encoding="utf-8"))
    for entry in supplements.get(digest, []):
        records.append(Passage(digest, entry["location"], len(records) + 1, entry["text"]))
    return records, needs_review


def validate_quotation(claim: str, citation: str, retrieved: list[Passage]) -> Passage:
    """The extractive drafting path emits complete retrieved passages verbatim."""
    for passage in retrieved:
        if passage.citation == citation and re.sub(r"\s+", " ", claim.strip()) == passage.text:
            return passage
    raise ValueError("Claim does not reproduce the cited retrieved passage")
