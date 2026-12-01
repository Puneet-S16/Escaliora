"""Manual NCH handoff following the observed chat flow."""

import json
from bisect import bisect_left
from decimal import Decimal
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.cases import owned_complaint, record_event
from app.dependencies import CurrentUser, Database
from app.drafts import facts
from app.models import NchKit, Package
from app.retrieval import digest

router = APIRouter(prefix="/complaints/{case_id}", tags=["NCH kit"])
RULES = json.loads(Path(__file__).with_name("handoff-rules-2026-11-29.json").read_text(encoding="utf-8"))
Value = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


class KitFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company: Value
    industry: Value
    category: Value
    nature: Value
    state: Value
    district: Value
    value_band: Value
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16000)]
    expectation: Value
    company_complaint: bool
    reference: Reference


class Confirmation(KitFields):
    revision: str


class Docket(BaseModel):
    number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def eligible(db, user, case_id, lock=False):
    case = owned_complaint(db, user.id, case_id, lock=lock)
    if case.status not in {"sent", "handed_off"}:
        raise HTTPException(409, "Complete company escalation before preparing an NCH handoff.")
    return case


def band(amount):
    if amount is None:
        return ""
    value = Decimal(amount)
    edges = RULES["nch"]["boundaries_inr"]
    if value in edges:
        return ""
    return RULES["nch"]["value_bands"][bisect_left(edges, value)]


def state(db, case):
    confirmed_facts = facts(case)
    description = "\n".join(
        f"{label}: {confirmed_facts.get(key, 'Missing')}"
        for label, key in (
            ("Product", "product_name"),
            ("Order or transaction ID", "reference"),
            ("Purchase date", "purchase_date"),
            ("Seller-registered contact", "seller_contact"),
            ("Company complaint number", "company_reference"),
            ("What happened", "description"),
        )
    )
    suggestions = dict(
        company=confirmed_facts.get("company", ""),
        industry="",
        category="",
        nature="",
        state=case.purchase_state or "",
        district=case.purchase_district or "",
        value_band=band(confirmed_facts.get("amount_paid")),
        description=description,
        expectation="",
        company_complaint=True,
        reference=confirmed_facts.get("company_reference", ""),
    )
    row = db.get(NchKit, case.id)
    basis = digest([str(case.id), confirmed_facts, suggestions, RULES])
    details = row.details if row else suggestions
    confirmed = bool(row and row.confirmed_version == digest([basis, details]))
    return {
        "rules": RULES["nch"],
        "details": details,
        "confirmed": confirmed,
        "docket": row.docket if row else None,
        "revision": digest([basis, details, confirmed]),
    }, basis


@router.get("/nch-kit")
def get_kit(case_id: UUID, user: CurrentUser, database: Database):
    return state(database, eligible(database, user, case_id))[0]


@router.put("/nch-kit")
def confirm(case_id: UUID, data: Confirmation, user: CurrentUser, database: Database):
    case = eligible(database, user, case_id, True)
    view, basis = state(database, case)
    if data.revision != view["revision"]:
        raise HTTPException(409, "Reopen the current kit and review your entries.")
    details = data.model_dump(exclude={"revision"})
    if not data.company_complaint and data.reference:
        raise HTTPException(422, "Clear the company reference or confirm the complaint.")
    row = database.get(NchKit, case.id) or NchKit(complaint_id=case.id)
    package = database.get(Package, (case.id, "nch"))
    if package and row.details != details:
        database.delete(package)
    row.details = details
    row.confirmed_version = digest([basis, details])
    database.add(row)
    record_event(database, case, "nch_kit_confirmed")
    database.commit()
    return state(database, case)[0]


@router.put("/nch-docket")
def save_docket(case_id: UUID, data: Docket, user: CurrentUser, database: Database):
    case = eligible(database, user, case_id, True)
    row = database.get(NchKit, case.id)
    if not row:
        raise HTTPException(409, "Review the NCH kit first.")
    if row.docket != data.number:
        row.docket = data.number
        record_event(database, case, "nch_docket_recorded")
        database.commit()
    return {"number": row.docket}
