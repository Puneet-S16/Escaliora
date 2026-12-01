"""Reviewed public passages bundled for offline manual drafting."""

import json
from functools import lru_cache
from pathlib import Path

from sqlalchemy import JSON, bindparam, text

from app.retrieval import digest

CATALOG_ID = "7e3702abe8144e0008e9b71ce43640fb2b3de80b22bc6ba891b587260425940e"


@lru_cache(maxsize=1)
def catalog():
    data = json.loads(Path(__file__).with_name("manual-sources.json").read_text(encoding="utf-8"))
    if digest(data) != CATALOG_ID:
        raise ValueError("Offline source catalog checksum mismatch")
    return data


def install_catalog(connection):
    statement = text("INSERT INTO source_corpora VALUES (:id, :manifest, CURRENT_TIMESTAMP)").bindparams(
        bindparam("manifest", type_=JSON)
    )
    connection.execute(statement, {"id": CATALOG_ID, "manifest": {"documents": catalog()["documents"]}})
