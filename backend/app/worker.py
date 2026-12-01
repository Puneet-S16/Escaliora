"""Scan durable deadlines and deliver explicitly approved development reminders to Mailpit."""

import smtplib
from email.message import EmailMessage

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import database_url
from app.models import Complaint, Deadline, Notification, TimelineEvent, User
from app.security import utc_now
from app.workflow import preview


def send_mail(message, notice_id):
    mail = EmailMessage()
    mail["From"] = message["sender"]
    mail["To"] = message["recipient"]
    if "reply_to" in message:
        mail["Reply-To"] = message["reply_to"]
    mail["Subject"] = message["subject"]
    mail["Message-ID"] = f"<{notice_id}@escaliora.invalid>"
    mail.set_content(message["body"])
    if "attachment" in message:
        mail.add_attachment(
            message["attachment"], maintype="application", subtype="zip", filename="nch-package.zip"
        )
    # A failed connection precedes any transmission. A disconnect during DATA is ambiguous.
    try:
        smtp = smtplib.SMTP("mailpit", 1025, timeout=8)
    except OSError:
        return "failed"
    try:
        smtp.send_message(mail)
        return "sent"
    except (smtplib.SMTPResponseException, smtplib.SMTPRecipientsRefused):
        return "failed"
    except OSError:
        return "delivery_unknown"
    finally:
        smtp.close()


def approved_message(database, case, notice_id):
    if case.status != "overdue" or not case.deadline or case.deadline.reminder_key != notice_id:
        return None
    message = preview(case, database.get(User, case.owner_id))
    return message if message["approved"] else None


def tick(engine, now=None, send=send_mail):
    now = now or utc_now()
    with Session(engine) as db, db.begin():
        cases = db.scalars(
            select(Complaint)
            .join(Deadline)
            .where(Complaint.status == "awaiting_response", Deadline.due_at <= now)
            .with_for_update(of=Complaint, skip_locked=True)
            .limit(100)
        ).all()
        for case in cases:
            deadline = case.deadline
            case.status = "overdue"
            case.updated_at = now
            db.add(TimelineEvent(complaint_id=case.id, occurred_at=now, kind="overdue"))
            state = "queued" if approved_message(db, case, deadline.reminder_key) else "unapproved"
            db.add(
                Notification(id=deadline.reminder_key, complaint_id=case.id, created_at=now, mail_state=state)
            )
    with Session(engine) as db:
        queued = db.execute(
            select(Notification.id, Notification.complaint_id)
            .where(Notification.mail_state == "queued")
            .order_by(Notification.created_at)
            .limit(100)
        ).all()
    for notice_id, case_id in queued:
        # Commit the claim before SMTP. After an interrupted send, leave reconciliation to the operator.
        with Session(engine) as db, db.begin():
            notice = db.scalar(
                select(Notification)
                .where(Notification.id == notice_id, Notification.mail_state == "queued")
                .with_for_update(skip_locked=True)
            )
            if notice is None:
                continue
            notice.mail_state = "delivery_unknown"
        with Session(engine) as db, db.begin():
            case = db.scalar(select(Complaint).where(Complaint.id == case_id).with_for_update())
            if case is None:
                continue
            notice = db.get(Notification, notice_id)
            message = approved_message(db, case, notice_id)
            notice.mail_state = send(message, notice_id) if message else "cancelled"


def main():
    from apscheduler.schedulers.blocking import BlockingScheduler

    engine = create_engine(database_url(), pool_pre_ping=True, hide_parameters=True)
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        tick, "interval", args=[engine], seconds=15, next_run_time=utc_now(), coalesce=True, max_instances=1
    )
    scheduler.start()


if __name__ == "__main__":
    main()
