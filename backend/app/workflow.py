import hashlib
import json
from datetime import timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.cases import ComplaintView, PageLimit, PageOffset, as_utc, owned_complaint, record_event
from app.dependencies import CurrentUser, Database
from app.models import Complaint, Notification, User

router = APIRouter(tags=["workflow"])
base = "/complaints/{case_id}"
IST = timezone(timedelta(hours=5, minutes=30))


class Action(BaseModel):
    action: Literal["register", "await_response", "resolve", "escalate", "close"]


class ResponseOutcome(BaseModel):
    outcome: Literal["resolved", "partly_resolved", "rejected", "no_real_answer"]


class Approval(BaseModel):
    version: str


def require_state(case, *states):
    if case.status not in states:
        raise HTTPException(409, "The complaint status changed or this action is unavailable.")


@router.post(base + "/actions", response_model=ComplaintView)
def transition(case_id: UUID, data: Action, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id, lock=True)
    states, target = {
        "register": (("draft",), "registered"),
        "await_response": (("registered",), "awaiting_response"),
        "resolve": (("responded", "overdue", "sent", "handed_off"), "resolved"),
        "escalate": (("responded", "overdue"), "escalation_drafting"),
        "close": (("resolved", "sent", "handed_off"), "closed"),
    }[data.action]
    require_state(case, *states)
    case.status = target
    record_event(database, case, target)
    database.commit()
    return case


@router.post(base + "/responses", response_model=ComplaintView)
def response(case_id: UUID, data: ResponseOutcome, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id, lock=True)
    require_state(case, "awaiting_response", "overdue", "responded")
    case.status = "resolved" if data.outcome == "resolved" else "responded"
    record_event(database, case, "response_" + data.outcome)
    database.commit()
    return case


def preview(case: Complaint, user: User):
    deadline = case.deadline
    if deadline is None:
        raise HTTPException(409, "Set a response deadline first.")
    due = as_utc(deadline.due_at).astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    message = {
        "sender": "reminders@escaliora.invalid",
        "recipient": user.email,
        "subject": "Response deadline reached",
        "body": f"Your response deadline of {due} has passed for complaint {case.id}. Open ESCALIORA to review it.",
    }
    snapshot = [str(deadline.reminder_key), deadline.revision, message]
    version = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    return {**message, "version": version, "approved": deadline.approved_digest == version}


@router.get(base + "/deadline/mail-preview")
def mail_preview(case_id: UUID, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id)
    current = preview(case, user)
    notice = database.get(Notification, case.deadline.reminder_key)
    return {**current, "retry": bool(notice and notice.mail_state == "failed")}


@router.post(base + "/deadline/mail-approval")
def approve(case_id: UUID, data: Approval, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id, lock=True)
    current = preview(case, user)
    if current["version"] != data.version:
        raise HTTPException(409, "Review the updated reminder.")
    notice = database.get(Notification, case.deadline.reminder_key)
    if notice and (case.status != "overdue" or notice.mail_state not in {"failed", "unapproved", "cancelled"}):
        raise HTTPException(409, "Reminder already processed.")
    case.deadline.approved_digest = data.version
    if notice:
        notice.mail_state = "queued"
    record_event(database, case, "reminder_approved")
    database.commit()
    return {"approved": True}


@router.delete(base + "/deadline/mail-approval")
def revoke(case_id: UUID, user: CurrentUser, database: Database):
    case = owned_complaint(database, user.id, case_id, lock=True)
    if case.deadline:
        case.deadline.approved_digest = None
    record_event(database, case, "reminder_revoked")
    database.commit()
    return {"approved": False}


@router.get("/notifications")
def notifications(user: CurrentUser, database: Database, offset: PageOffset = 0, limit: PageLimit = 50):
    rows = database.execute(
        select(Notification, Complaint.title)
        .join(Complaint)
        .where(Complaint.owner_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": n.id,
            "complaint_id": n.complaint_id,
            "title": title,
            "created_at": as_utc(n.created_at),
            "read": n.read,
            "mail_state": n.mail_state,
        }
        for n, title in rows
    ]


@router.patch("/notifications/{notice_id}")
def mark_read(notice_id: UUID, user: CurrentUser, database: Database):
    notice = database.scalar(
        select(Notification).join(Complaint).where(Notification.id == notice_id, Complaint.owner_id == user.id)
    )
    if notice is None:
        raise HTTPException(404, "Reminder not found.")
    notice.read = True
    database.commit()
    return {"read": True}
