"""Review, approve and hand off the exact stored package."""

import hashlib
import os
from io import BytesIO
from typing import Literal
from uuid import UUID
from zipfile import ZipFile

import pymupdf
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from app import drafts
from app.cases import as_utc, owned_complaint, record_event
from app.dependencies import AppSettings, CurrentUser, Database
from app.evidence_formats import pdf_executor
from app.models import Evidence, Package, Submission, TimelineEvent
from app.nch import RULES, state
from app.package_files import PackageInputError, package_bytes
from app.retrieval import digest
from app.security import utc_now
from app.worker import send_mail
from app.workflow import IST

Target = Literal["nch", "ejagriti"]
router = APIRouter(prefix="/complaints/{case_id}/packages/{target}", tags=["packages"])


class Selection(BaseModel):
    evidence: list[UUID] = Field(max_length=40)


def contents(db, case, user, target, ids):
    row = drafts.current(db, case)
    if case.status not in {"sent", "handed_off"} or not row or not row.approved_at:
        raise HTTPException(409, "Complete the approved company escalation before preparing a package.")
    if row.snapshot["confirmed"] != drafts.facts(case) or row.snapshot["corpus"] != drafts.corpus_for(db, user):
        raise HTTPException(409, "Review an updated draft for the current facts and sources.")
    kit = None
    if target == "nch":
        view, _ = state(db, case)
        if not view["confirmed"]:
            raise HTTPException(409, "Confirm the current NCH kit values first.")
        kit = view["details"]
    rows = db.scalars(select(Evidence).where(Evidence.complaint_id == case.id, Evidence.id.in_(ids))).all()
    by_id = {r.id: r for r in rows}
    if len(by_id) != len(ids):
        raise HTTPException(409, "Review the selected evidence and prepare a fresh package.")
    selected = [by_id[i] for i in ids]
    chronology = []
    if target == "ejagriti":
        recorded = db.scalars(
            select(TimelineEvent)
            .where(
                TimelineEvent.complaint_id == case.id,
                TimelineEvent.kind.in_(
                    [
                        "registered",
                        "awaiting_response",
                        "overdue",
                        "response_partly_resolved",
                        "response_rejected",
                        "response_no_real_answer",
                        "company_email_sent",
                    ]
                ),
            )
            .order_by(TimelineEvent.occurred_at, TimelineEvent.id)
        )
        chronology = [
            (
                as_utc(event.occurred_at).astimezone(IST).strftime("%Y-%m-%d %H:%M IST"),
                event.kind.replace("_", " ").capitalize(),
            )
            for event in recorded
        ]
    basis = digest(
        [
            str(case.id),
            user.email,
            target,
            row.digest,
            kit,
            RULES,
            chronology,
            [[str(r.id), r.sha256, r.name] for r in selected],
        ]
    )
    return basis, row.snapshot, kit, selected, chronology


def mail_fields(user):
    return {
        "sender": "escalations@escaliora.invalid",
        "recipient": RULES["nch"]["email"],
        "reply_to": user.email,
        "subject": "Consumer grievance package",
        "body": "Please find my approved grievance package attached.",
    }


def describe(row, user):
    with ZipFile(BytesIO(row.archive)) as z:
        files = []

        def page_count(data):
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                return len(doc)

        for i in z.infolist():
            pages = pdf_executor.submit(page_count, z.read(i)).result() if i.filename.endswith(".pdf") else 1
            files.append({"name": i.filename, "size": i.file_size, "pages": pages})
    return {
        "version": row.version,
        "approved": bool(row.approved_at),
        "files": files,
        "mail": mail_fields(user) if row.target == "nch" and os.getenv("APP_ENV") != "production" else None,
        "filing_notice": {
            "text": RULES["ejagriti"]["limitation"],
            "url": RULES["ejagriti"]["limitation_source"]["url"],
        }
        if row.target == "ejagriti"
        else None,
    }


@router.post("/prepare")
def prepare(
    case_id: UUID, target: Target, data: Selection, user: CurrentUser, database: Database, settings: AppSettings
):
    case = owned_complaint(database, user.id, case_id, lock=True)
    basis, snapshot, kit, selected, chronology = contents(database, case, user, target, data.evidence)
    row = database.get(Package, (case.id, target))
    if row and row.basis == basis:
        return describe(row, user)
    try:
        archive = package_bytes(
            target, user.email, snapshot, kit, selected, settings.private_storage_root, chronology
        )
    except PackageInputError as error:
        raise HTTPException(422, str(error)) from error
    except (OSError, RuntimeError, ValueError) as error:
        raise HTTPException(
            422, "Package preparation failed. Check the selected files, their format and size, and retry."
        ) from error
    row = row or Package(complaint_id=case.id, target=target)
    row.selection = [str(i) for i in data.evidence]
    row.basis = basis
    row.version = digest(
        [basis, hashlib.sha256(archive).hexdigest(), mail_fields(user) if target == "nch" else None]
    )
    row.archive = archive
    row.approved_at = None
    database.add(row)
    record_event(database, case, "package_prepared")
    database.commit()
    return describe(row, user)


def checked(db, user, case, target, version):
    row = db.get(Package, (case.id, target))
    if not row or row.version != version:
        raise HTTPException(409, "Review the latest package.")
    basis, *_ = contents(db, case, user, target, [UUID(i) for i in row.selection])
    if basis != row.basis:
        raise HTTPException(409, "The case or evidence changed. Prepare a new package.")
    return row


@router.get("/preview")
def preview(
    case_id: UUID, target: Target, version: str, name: str, user: CurrentUser, database: Database, page: int = 1
):
    case = owned_complaint(database, user.id, case_id)
    row = checked(database, user, case, target, version)
    with ZipFile(BytesIO(row.archive)) as z:
        if name not in z.namelist():
            raise HTTPException(404, "Package entry unavailable.")
        data = z.read(name)
    if name.endswith(".pdf"):

        def render():
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                if not 1 <= page <= len(doc):
                    raise HTTPException(404, "Page unavailable.")
                pg = doc[page - 1]
                zoom = min(2, 1800 / max(pg.rect.width, pg.rect.height))
                return pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png"), len(doc)

        image, count = pdf_executor.submit(render).result()
        return Response(image, media_type="image/png", headers={"X-Page-Count": str(count)})
    return Response(data, media_type="text/plain")


@router.post("/approve")
def approve(case_id: UUID, target: Target, data: drafts.Version, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id, lock=True)
    row = checked(database, user, case, target, data.version)
    if not row.approved_at:
        row.approved_at = utc_now()
        record_event(database, case, "package_approved")
        database.commit()
    return describe(row, user)


@router.get("/download")
def download(case_id: UUID, target: Target, version: str, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id)
    row = checked(database, user, case, target, version)
    if not row.approved_at:
        raise HTTPException(409, "Approve this exact package before downloading.")
    return Response(
        row.archive,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{target}-package.zip"'},
    )


@router.post("/send")
def send(case_id: UUID, target: Target, data: drafts.Version, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id, lock=True)
    row = checked(database, user, case, target, data.version)
    if os.getenv("APP_ENV") == "production":
        raise HTTPException(403, "Download the approved package for manual handoff.")
    if target != "nch" or not row.approved_at:
        raise HTTPException(409, "Approve the NCH package and review the email before sending.")
    if len(row.archive) > 10_000_000:
        raise HTTPException(422, "Package exceeds the app email size limit. Download the approved archive.")
    prior = database.scalar(
        select(Submission)
        .where(
            Submission.complaint_id == case.id,
            Submission.channel == "nch_email",
            Submission.approval == row.version,
            Submission.status != "failed",
        )
        .limit(1)
    )
    if prior:
        raise HTTPException(409, "Check the recorded NCH delivery before sending again.")
    message = mail_fields(user)
    message["attachment"] = row.archive
    item = Submission(
        complaint_id=case.id, channel="nch_email", approval=row.version, status="sending", created_at=utc_now()
    )
    database.add(item)
    database.commit()
    outcome = send_mail(message, item.id)
    item.status = outcome
    record_event(database, case, "nch_email_" + outcome)
    database.commit()
    if outcome != "sent":
        raise HTTPException(
            502, "Delivery failed. Retry." if outcome == "failed" else "Delivery uncertain. Check Mailpit."
        )
    return {"status": outcome}


@router.post("/handoff")
def record_handoff(case_id: UUID, target: Target, data: drafts.Version, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id, lock=True)
    row = checked(database, user, case, target, data.version)
    if not row.approved_at:
        raise HTTPException(409, "Approve the package before recording handoff.")
    channel = target + "_manual"
    prior = database.scalar(
        select(Submission.id)
        .where(
            Submission.complaint_id == case.id,
            Submission.channel == channel,
            Submission.approval == row.version,
        )
        .limit(1)
    )
    if not prior:
        database.add(
            Submission(
                complaint_id=case.id,
                channel=channel,
                approval=row.version,
                status="handed_off",
                created_at=utc_now(),
            )
        )
        case.status = "handed_off"
        record_event(database, case, "package_handed_off")
        database.commit()
    return {"status": "handed_off"}
