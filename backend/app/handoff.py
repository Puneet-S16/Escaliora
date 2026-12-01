"""Approved company escalation, captured locally in Mailpit."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from app import drafts
from app.cases import owned_complaint, record_event
from app.dependencies import AppSettings, CurrentUser, Database
from app.models import Submission
from app.retrieval import digest
from app.security import keyed_digest, utc_now
from app.worker import send_mail

router = APIRouter(prefix="/complaints/{case_id}", tags=["handoff"])


class Recipient(BaseModel):
    recipient: EmailStr


class Send(Recipient):
    approval: str = Field(pattern=r"^[0-9a-f]{64}$")


def company_message(case, user, row, recipient):
    snapshot = row.snapshot
    paragraphs = ["Dear Grievance Officer,"]
    for field in snapshot["facts"]:
        paragraphs.append(f"{field.replace('_', ' ').capitalize()}: {snapshot['confirmed'][field]}")
    sources = {s["citation"]: s for s in snapshot["sources"]}
    for number, citation in enumerate(snapshot["citations"], 1):
        source = sources[citation]
        meta = source["metadata"]
        paragraphs.append(f"{source['passage']} [{number}] {meta['title']}, {meta['location']} {meta['url']}")
    if not snapshot["citations"]:
        paragraphs.append("Supporting legal passage not found.")
    paragraphs.append(snapshot["remedy"])
    return {
        "sender": "escalations@escaliora.invalid",
        "recipient": recipient,
        "reply_to": user.email,
        "subject": f"Company grievance - {case.title}",
        "body": "\n\n".join(paragraphs),
    }


def preview(db, case, user, recipient, settings):
    row = drafts.current(db, case)
    if not row or not row.approved_at or case.status != "approved":
        raise HTTPException(409, "Approve the latest company draft first.")
    drafts.checked(db, case, user, drafts.Version(version=row.digest))
    message = company_message(case, user, row, recipient)
    route = "Private Mailpit catcher"
    if any(c in message["subject"] for c in "\r\n"):
        raise HTTPException(422, "Use a single-line complaint title before sending.")
    approval = keyed_digest(settings.session_secret, "company-email", digest([row.digest, message, route]))
    return {"message": message, "approval": approval, "draft_version": row.version, "route": route}


@router.post("/company-email/preview")
def preview_company(
    case_id: UUID, data: Recipient, user: CurrentUser, database: Database, settings: AppSettings
):
    return preview(database, owned_complaint(database, user.id, case_id), user, data.recipient, settings)


@router.get("/submissions")
def submissions(case_id: UUID, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id)
    rows = database.scalars(
        select(Submission).where(Submission.complaint_id == case.id).order_by(Submission.created_at)
    )
    return [
        {"id": row.id, "channel": row.channel, "status": row.status, "created_at": row.created_at}
        for row in rows
    ]


@router.post("/company-email/send")
def send_company(case_id: UUID, data: Send, user: CurrentUser, database: Database, settings: AppSettings):
    case = owned_complaint(database, user.id, case_id, lock=True)
    item = preview(database, case, user, data.recipient, settings)
    if item["approval"] != data.approval:
        raise HTTPException(409, "Review the latest recipient and message.")
    row = database.scalar(
        select(Submission)
        .where(
            Submission.complaint_id == case.id,
            Submission.channel == "company_email",
            Submission.status.in_(["sending", "delivery_unknown", "sent"]),
        )
        .limit(1)
    )
    if row:
        raise HTTPException(409, "Check the recorded delivery before sending again.")
    row = Submission(
        complaint_id=case.id,
        approval=data.approval,
        status="sending",
        channel="company_email",
        created_at=utc_now(),
    )
    database.add(row)
    database.commit()
    # Persist the dispatch before SMTP so a crash cannot cause an automatic duplicate.
    outcome = send_mail(item["message"], row.id)
    database.expire_all()
    case = owned_complaint(database, user.id, case_id, lock=True)
    row.status = outcome
    latest = drafts.current(database, case)
    if outcome == "sent" and case.status == "approved" and latest and latest.version == item["draft_version"]:
        case.status = "sent"
    record_event(database, case, "company_email_" + outcome)
    database.commit()
    if outcome != "sent":
        raise HTTPException(
            502,
            "Delivery failed. Retry."
            if outcome == "failed"
            else "Delivery uncertain. Check the mail transport before retrying.",
        )
    return {"id": row.id, "status": outcome}
