"""Local embeddings and exact pgvector search pinned to the user's reviewed corpus."""

import hashlib
import json
import math
import re
from collections import Counter
from functools import lru_cache

from sqlalchemy import text

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL, revision=REVISION, device="cpu", trust_remote_code=False)


def embeddings(texts):
    return encoder().encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()


def linked_subject(question):
    """Extract the referenced subject of an applicability question, if explicit."""
    parts = re.split(r"\b(?:appl(?:y|ies) to|applicable to)\b", question, maxsplit=1, flags=re.I)
    return parts[1].strip(" ?.\n") if len(parts) == 2 else ""


def subject_terms(value):
    terms = re.findall(r"[a-z0-9]+", value.lower())
    return [
        term.removesuffix("s")
        for term in terms
        if len(term) > 1
        and term not in {"the", "of", "for", "and", "in", "on", "an", "or", "to", "provision", "provisions"}
    ]


def include_linked_subject(dense, candidates, subject):
    """Reserve one result for a strong match to the linked subject in source headings."""
    terms = set(subject_terms(subject))
    if len(terms) < 2 or not dense or not candidates:
        return dense
    headings = [
        set(subject_terms(row["metadata"]["title"] + " " + row["metadata"].get("section", "")))
        for row in candidates
    ]
    frequency = Counter(term for heading in headings for term in heading)
    weights = {term: math.log1p((len(headings) + 1) / (frequency[term] + 1)) for term in terms}

    def rank(index):
        matched = terms & headings[index]
        return sum(weights[t] for t in sorted(matched)), len(matched)

    best = max(range(len(candidates)), key=rank)
    weight, count = rank(best)
    row = candidates[best]
    if (
        count < 2
        or weight < 0.75 * sum(weights.values())
        or any(r["citation"] == row["citation"] for r in dense)
    ):
        return dense
    return [dense[0], dict(row, retrieval_method="linked_subject_heading"), *dense[1:]][:5]


def retrieve(db, user_id, question):
    corpus = db.scalar(
        text("SELECT corpus FROM source_approvals WHERE user_id = :user_id"), {"user_id": user_id}
    )
    if corpus is None:
        raise ValueError("Review and approve a source corpus before retrieving passages.")
    vector = json.dumps(embeddings([question])[0], allow_nan=False)
    rows = db.execute(
        text("""
        SELECT citation, metadata, passage, 1 - (embedding <=> CAST(:vector AS vector)) AS score
        FROM source_chunks WHERE corpus = :corpus
        ORDER BY embedding <=> CAST(:vector AS vector), citation LIMIT 5
    """),
        {"corpus": corpus, "vector": vector},
    ).mappings()
    dense = [dict(row) for row in rows]
    subject = linked_subject(question)
    if subject:
        candidates = (
            db.execute(
                text("""
            SELECT citation, metadata, passage, 1 - (embedding <=> CAST(:vector AS vector)) AS score
            FROM source_chunks WHERE corpus = :corpus ORDER BY citation
        """),
                {"corpus": corpus, "vector": vector},
            )
            .mappings()
            .all()
        )
        dense = include_linked_subject(dense, candidates, subject)
    return corpus, dense
