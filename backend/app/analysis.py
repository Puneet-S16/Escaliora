import hmac
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select, update

from app.cases import ComplaintPatch, ComplaintView, apply_changes, owned_complaint, record_event
from app.dependencies import AppSettings, CurrentUser, Database, require_synthetic_harness
from app.evidence_formats import PARSER_ERRORS
from app.extraction import OCRUnavailable, read_page
from app.identifier_review import review_identifiers
from app.inference import ModelUnavailable, destination, infer, request_body
from app.models import AnalysisOCRPage, AnalysisRequest, Evidence, ExtractedFact
from app.security import keyed_digest, utc_now
from app.storage import private_path

router = APIRouter(prefix="/complaints/{case_id}/analysis", tags=["analysis"])


class Consent(BaseModel):
    request_id: UUID
    approved_version: str = Field(pattern=r"^[0-9a-f]{64}$")


def prepare(case_id, user, database, settings):
    owned_complaint(database, user.id, case_id)
    items = database.scalars(
        select(Evidence).where(Evidence.complaint_id == case_id).order_by(Evidence.id)
    ).all()
    if not items:
        raise HTTPException(422, "Upload evidence before running analysis.")
    try:
        endpoint, model = destination()
    except ModelUnavailable as error:
        raise HTTPException(503, str(error)) from error
    readings = {}
    sources = {}
    locations = {}
    size = 0
    for index, item in enumerate(items, 1):
        for page in range(1, item.preview_pages + 1):
            key = f"Document {index}, page {page}"
            try:
                reading = read_page(
                    private_path(settings.private_storage_root, item.storage_key), item.mime_type, page
                )
            except (OCRUnavailable, OSError, *PARSER_ERRORS) as error:
                raise HTTPException(
                    422, f"{key} could not be read. Check the file or OCR installation and retry."
                ) from error
            readings[key] = reading
            text = reading.text
            size += len(text)
            if size > 180_000:
                raise HTTPException(422, "Evidence exceeds the analysis text limit.")
            sources[key] = text
            locations[key] = {"id": str(item.id), "filename": item.name, "page": page, "sha256": item.sha256}
    body = request_body(model, sources)
    version = keyed_digest(
        settings.session_secret,
        "analysis",
        json.dumps([str(user.id), str(case_id), endpoint, body, locations], sort_keys=True),
    )
    return endpoint, body, locations, version, readings


@router.post("/preview", dependencies=[Depends(require_synthetic_harness)])
def preview(case_id: UUID, user: CurrentUser, database: Database, settings: AppSettings):
    endpoint, body, locations, version, readings = prepare(case_id, user, database, settings)
    prepared = AnalysisRequest(
        complaint_id=case_id, version=version, destination=endpoint, created_at=utc_now()
    )
    database.add(prepared)
    database.commit()
    return {
        "id": prepared.id,
        "destination": endpoint,
        "request": body,
        "sources": locations,
        "version": version,
    }


def pending(case_id, request_id):
    return update(AnalysisRequest).where(
        AnalysisRequest.id == request_id,
        AnalysisRequest.complaint_id == case_id,
        AnalysisRequest.cancelled_at.is_(None),
        AnalysisRequest.approved_at.is_(None),
    )


@router.delete("/{request_id}", status_code=204)
def cancel(case_id: UUID, request_id: UUID, user: CurrentUser, database: Database):
    owned_complaint(database, user.id, case_id)
    if not database.execute(pending(case_id, request_id).values(cancelled_at=utc_now())).rowcount:
        raise HTTPException(409, "Request is no longer pending.")
    database.commit()


@router.post("/run", dependencies=[Depends(require_synthetic_harness)])
def run(case_id: UUID, consent: Consent, user: CurrentUser, database: Database, settings: AppSettings):
    endpoint, body, locations, version, readings = prepare(case_id, user, database, settings)
    if not hmac.compare_digest(consent.approved_version, version):
        raise HTTPException(409, "Evidence or model settings changed. Review the new request.")
    claim = pending(case_id, consent.request_id).where(AnalysisRequest.version == version)
    if not database.execute(claim.values(approved_at=utc_now())).rowcount:
        raise HTTPException(409, "Prepare a new request before approving.")
    for key, reading in readings.items():
        if reading.original_ocr is not None:
            source = locations[key]
            database.add(
                AnalysisOCRPage(
                    request_id=consent.request_id,
                    evidence_id=UUID(source["id"]),
                    page=source["page"],
                    raw_ocr=reading.original_ocr,
                    processed_ocr=reading.text,
                )
            )
    database.commit()
    try:
        result = infer(endpoint, body)
    except ModelUnavailable as error:
        raise HTTPException(503, str(error)) from error
    complaint = owned_complaint(database, user.id, case_id, lock=True)
    ids = set(database.scalars(select(Evidence.id).where(Evidence.complaint_id == case_id)))
    if ids != {UUID(source["id"]) for source in locations.values()}:
        raise HTTPException(409, "Evidence changed during analysis. Prepare a new request.")
    issues = review_identifiers(result, readings, {source["filename"] for source in locations.values()})
    fact_ids = {}
    for name, fact in result.fields.items():
        if fact:
            source = locations[fact.source]
            row = ExtractedFact(
                request_id=consent.request_id,
                evidence_id=UUID(source["id"]),
                page=source["page"],
                field_name=name,
                proposed=fact.value,
                quote=fact.quote,
                confidence=fact.confidence,
                status="uncertain" if name in issues else "pending",
            )
            database.add(row)
            database.flush()
            fact_ids[name] = row.id
    record_event(database, complaint, "analysis_completed")
    database.commit()
    for name in issues:
        result.fields[name] = None
    return {"analysis": result, "uncertain": list(issues), "sources": locations, "fact_ids": fact_ids}


class Review(BaseModel):
    decision: Literal["confirm", "reject"]
    value: str | None = Field(default=None, max_length=500)


@router.get("/facts")
def pending_facts(case_id: UUID, user: CurrentUser, database: Database):
    owned_complaint(database, user.id, case_id)
    rows = database.execute(
        select(ExtractedFact, Evidence.name)
        .join(Evidence)
        .where(Evidence.complaint_id == case_id, ExtractedFact.status.in_(["pending", "uncertain"]))
        .order_by(Evidence.uploaded_at, ExtractedFact.field_name)
    )
    return [
        {
            "id": fact.id,
            "field": fact.field_name,
            "value": fact.proposed,
            "filename": filename,
            "page": fact.page,
            "quote": fact.quote,
            "confidence": fact.confidence,
            "uncertain": fact.status == "uncertain",
            "evidence_id": fact.evidence_id,
        }
        for fact, filename in rows
    ]


@router.patch("/facts/{fact_id}", response_model=ComplaintView)
def review(case_id: UUID, fact_id: UUID, data: Review, user: CurrentUser, database: Database):
    complaint = owned_complaint(database, user.id, case_id, lock=True)
    fact = database.scalar(
        select(ExtractedFact)
        .join(Evidence)
        .where(ExtractedFact.id == fact_id, Evidence.complaint_id == case_id)
    )
    if fact is None:
        raise HTTPException(404, "Fact not found.")
    if fact.status not in {"pending", "uncertain"}:
        raise HTTPException(409, "This fact has already been reviewed.")
    if data.decision == "confirm":
        if fact.status == "uncertain" and not (data.value and data.value.strip()):
            raise HTTPException(422, "Inspect the source and enter the identifier before confirming.")
        name = fact.field_name
        value = (data.value if data.value is not None else fact.proposed).strip()
        changes = {name: value}
        if name == "provider_name":
            changes = {"provider": {"name": value}}
        elif name not in {"company_reference", "complaint_date"}:
            changes = {"transaction": {"reference" if name == "order_reference" else name: value}}
        try:
            apply_changes(database, complaint, ComplaintPatch.model_validate(changes))
        except ValidationError as error:
            raise HTTPException(422, "Check the corrected value and try again.") from error
        fact.confirmed = value
        fact.status = "confirmed"
    else:
        fact.status = "rejected"
    fact.reviewed_at = utc_now()
    record_event(database, complaint, "fact_" + fact.status)
    database.commit()
    return complaint
