from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.dependencies import AppSettings, CurrentUser, Database
from app.models import (
    Complaint,
    Deadline,
    DraftVersion,
    Evidence,
    Package,
    Provider,
    PurchaseTransaction,
    StoredFile,
    TimelineEvent,
)
from app.security import utc_now
from app.storage import collect_discarded_files

router = APIRouter(prefix="/complaints", tags=["complaints"])


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


UtcDateTime = Annotated[datetime, AfterValidator(as_utc)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
PageOffset = Annotated[int, Query(ge=0)]
PageLimit = Annotated[int, Query(ge=1, le=100)]


class ProviderFields(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    name: Title


class TransactionFields(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    product_name: Title | None = None
    purchase_date: date | None = None
    amount_paid: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)] | None = None
    reference: ShortText | None = None
    seller_contact: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=254)] | None
    ) = None


class DeadlineFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    due_at: Annotated[AwareDatetime, AfterValidator(as_utc)]


class ComplaintPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=12000)] | None = None
    complaint_date: date | None = None
    company_reference: ShortText | None = None
    purchase_state: ShortText | None = None
    purchase_district: ShortText | None = None
    provider: ProviderFields | None = None
    transaction: TransactionFields | None = None
    deadline: DeadlineFields | None = None


class ComplaintCreate(ComplaintPatch):
    title: Title


class ComplaintSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    status: str
    updated_at: UtcDateTime


class DeadlineView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    due_at: UtcDateTime
    revision: int


class ComplaintView(ComplaintSummary):
    description: str | None
    complaint_date: date | None
    company_reference: str | None
    purchase_state: str | None
    purchase_district: str | None
    provider: ProviderFields | None
    transaction: TransactionFields | None
    deadline: DeadlineView | None
    created_at: UtcDateTime


class TimelineItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    occurred_at: UtcDateTime


def owned_complaint(database: Session, owner_id: UUID, case_id: UUID, *, lock: bool = False) -> Complaint:
    query = select(Complaint).where(Complaint.id == case_id, Complaint.owner_id == owner_id)
    if lock:
        query = query.with_for_update()
    complaint = database.scalar(query)
    if complaint is None:
        raise HTTPException(404, "Complaint not found.")
    return complaint


def record_event(database: Session, complaint: Complaint, kind: str) -> None:
    now = utc_now()
    complaint.updated_at = now
    database.add(TimelineEvent(complaint_id=complaint.id, kind=kind, occurred_at=now))


def apply_changes(database: Database, complaint: Complaint, changes: ComplaintPatch) -> None:
    fields = changes.model_fields_set
    if fields and complaint.status in {"approved", "sent", "handed_off"}:
        complaint.status = "escalation_drafting"
        database.execute(
            update(DraftVersion).where(DraftVersion.complaint_id == complaint.id).values(approved_at=None)
        )
        database.execute(delete(Package).where(Package.complaint_id == complaint.id))
    values = changes.model_dump(exclude_unset=True, exclude={"provider", "transaction", "deadline"})
    if "title" in values and values["title"] is None:
        raise HTTPException(422, "Enter a complaint title.")
    for field, value in values.items():
        setattr(complaint, field, value)
    if "provider" in fields:
        if changes.provider is None:
            complaint.provider = None
        elif complaint.provider is None:
            complaint.provider = Provider(name=changes.provider.name)
        else:
            complaint.provider.name = changes.provider.name
    if "transaction" in fields:
        if changes.transaction is None:
            complaint.transaction = None
        else:
            if complaint.transaction is None:
                complaint.transaction = PurchaseTransaction()
            for field, value in changes.transaction.model_dump(exclude_unset=True).items():
                setattr(complaint.transaction, field, value)
    if "deadline" in fields:
        changed = (complaint.deadline is None) != (changes.deadline is None) or (
            complaint.deadline is not None
            and changes.deadline is not None
            and as_utc(complaint.deadline.due_at) != changes.deadline.due_at
        )
        if changes.deadline is None:
            complaint.deadline = None
        elif complaint.deadline is None:
            complaint.deadline = Deadline(due_at=changes.deadline.due_at)
        elif as_utc(complaint.deadline.due_at) != changes.deadline.due_at:
            complaint.deadline.due_at = changes.deadline.due_at
            complaint.deadline.revision += 1
            complaint.deadline.reminder_key = uuid4()
            complaint.deadline.approved_digest = None
        if changed and complaint.status == "overdue":
            complaint.status = "awaiting_response"


@router.get("", response_model=list[ComplaintSummary])
def list_complaints(user: CurrentUser, database: Database, offset: PageOffset = 0, limit: PageLimit = 50):
    return database.scalars(
        select(Complaint)
        .where(Complaint.owner_id == user.id)
        .order_by(Complaint.updated_at.desc(), Complaint.id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.post("", response_model=ComplaintView, status_code=201)
def create_complaint(data: ComplaintCreate, user: CurrentUser, database: Database):
    now = utc_now()
    complaint = Complaint(owner_id=user.id, title=data.title, created_at=now, updated_at=now)
    apply_changes(database, complaint, data)
    database.add(complaint)
    database.flush()
    record_event(database, complaint, "complaint_created")
    database.commit()
    return complaint


@router.get("/{case_id}", response_model=ComplaintView)
def get_complaint(case_id: UUID, user: CurrentUser, database: Database):
    return owned_complaint(database, user.id, case_id)


@router.patch("/{case_id}", response_model=ComplaintView)
def edit_complaint(case_id: UUID, data: ComplaintPatch, user: CurrentUser, database: Database):
    complaint = owned_complaint(database, user.id, case_id, lock=True)
    apply_changes(database, complaint, data)
    if data.model_fields_set:
        record_event(database, complaint, "complaint_updated")
    database.commit()
    return complaint


@router.delete("/{case_id}", status_code=204)
def delete_complaint(case_id: UUID, user: CurrentUser, database: Database, settings: AppSettings):
    complaint = owned_complaint(database, user.id, case_id, lock=True)
    database.execute(
        update(StoredFile)
        .where(StoredFile.key.in_(select(Evidence.storage_key).where(Evidence.complaint_id == case_id)))
        .values(state="discard")
    )
    database.delete(complaint)
    database.commit()
    collect_discarded_files(database, settings.private_storage_root)
    return Response(status_code=204)


@router.get("/{case_id}/timeline", response_model=list[TimelineItem])
def complaint_timeline(
    case_id: UUID,
    user: CurrentUser,
    database: Database,
    offset: PageOffset = 0,
    limit: PageLimit = 50,
):
    owned_complaint(database, user.id, case_id)
    return database.scalars(
        select(TimelineEvent)
        .where(TimelineEvent.complaint_id == case_id)
        .order_by(TimelineEvent.occurred_at.desc(), TimelineEvent.id)
        .offset(offset)
        .limit(limit)
    ).all()
