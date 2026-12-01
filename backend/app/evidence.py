import asyncio
import hashlib
import os
from datetime import timedelta
from pathlib import Path
from typing import Annotated
from urllib.parse import unquote
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from app.cases import PageLimit, PageOffset, UtcDateTime, owned_complaint, record_event
from app.config import Settings
from app.dependencies import AppSettings, CurrentUser, Database
from app.evidence_formats import IMAGE_TYPES, PARSER_ERRORS, InvalidEvidence, inspect_evidence, render_preview
from app.extraction import OCRUnavailable, extract_page
from app.models import Complaint, Evidence, StoredFile
from app.security import utc_now
from app.storage import collect_discarded_files, private_path, publish_staged_file, staging_path

router = APIRouter(tags=["evidence"])
ALLOWED_SUFFIXES = {".pdf", ".docx", ".eml", ".txt", *IMAGE_TYPES}
UPLOAD_TIMEOUT_SECONDS = 90


class EvidenceItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    mime_type: str
    size_bytes: int
    sha256: str
    preview_pages: int
    uploaded_at: UtcDateTime


def owned_evidence(database: Database, user: CurrentUser, evidence_id: UUID) -> Evidence:
    evidence = database.scalar(
        select(Evidence)
        .join(Complaint, Evidence.complaint_id == Complaint.id)
        .where(Evidence.id == evidence_id, Complaint.owner_id == user.id)
    )
    if evidence is None:
        raise HTTPException(404, "Evidence not found.")
    return evidence


def evidence_name(request: Request) -> str:
    try:
        raw = request.headers.get("X-Evidence-Name", "")
        name = unquote(raw, errors="strict")
    except UnicodeError as error:
        raise HTTPException(400, "The filename could not be read.") from error
    if (
        not 0 < len(name) <= 255
        or name != name.strip()
        or any(not char.isprintable() or char in "/\\" for char in name)
    ):
        raise HTTPException(400, "Choose a file with a valid filename.")
    if Path(name).suffix.lower() not in ALLOWED_SUFFIXES:
        raise HTTPException(415, "Choose a PDF, PNG, JPEG, WebP, TIFF, EML, TXT or DOCX file.")
    return name


def lock_upload(database: Database, key: UUID) -> StoredFile:
    storage = database.scalar(
        select(StoredFile).where(StoredFile.key == key, StoredFile.state == "reserved").with_for_update()
    )
    if storage is None:
        raise HTTPException(409, "The upload expired. Select the file and try again.")
    return storage


def declared_size(request: Request, limit: int) -> int | None:
    lengths = set()
    for header in ("Content-Length", "X-Evidence-Size"):
        value = request.headers.get(header)
        if value is None:
            continue
        if not value.isascii() or not value.isdecimal() or len(value) > 20:
            raise HTTPException(400, "Invalid upload length.")
        lengths.add(int(value))
    if len(lengths) > 1:
        raise HTTPException(400, "Upload length does not match the selected file.")
    count = next(iter(lengths), None)
    if count is not None and count > limit:
        raise HTTPException(413, "File exceeds the evidence upload limit.")
    return count


async def write_upload(request: Request, settings: Settings, key: UUID) -> tuple[int, str]:
    root = settings.private_storage_root
    await run_in_threadpool(root.mkdir, mode=0o700, parents=True, exist_ok=True)
    size = 0
    digest = hashlib.sha256()
    path = staging_path(root, key)
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as output:
        async with asyncio.timeout(UPLOAD_TIMEOUT_SECONDS):
            async for chunk in request.stream():
                size += len(chunk)
                if size > settings.max_evidence_bytes:
                    raise HTTPException(413, "File exceeds the evidence upload limit.")
                digest.update(chunk)
                await run_in_threadpool(output.write, chunk)
        await run_in_threadpool(output.flush)
        await run_in_threadpool(os.fsync, output.fileno())
    if size == 0:
        raise HTTPException(422, "Choose a nonempty file.")
    return size, digest.hexdigest()


def finalize_upload(
    database: Database,
    settings: Settings,
    user: CurrentUser,
    case_id: UUID,
    stored: StoredFile,
    name: str,
    size: int,
    digest: str,
) -> Evidence:
    root = settings.private_storage_root
    detected = inspect_evidence(staging_path(root, stored.key), Path(name).suffix.lower())
    complaint = owned_complaint(database, user.id, case_id, lock=True)
    publish_staged_file(root, stored.key)
    stored.state = "live"
    evidence = Evidence(
        complaint_id=complaint.id,
        storage_key=stored.key,
        name=name,
        mime_type=detected.mime_type,
        size_bytes=size,
        sha256=digest,
        preview_pages=detected.pages,
        uploaded_at=utc_now(),
    )
    database.add(evidence)
    record_event(database, complaint, "evidence_added")
    database.commit()
    return evidence


@router.get("/complaints/{case_id}/evidence", response_model=list[EvidenceItem])
def list_evidence(
    case_id: UUID,
    user: CurrentUser,
    database: Database,
    offset: PageOffset = 0,
    limit: PageLimit = 50,
):
    owned_complaint(database, user.id, case_id)
    return database.scalars(
        select(Evidence)
        .where(Evidence.complaint_id == case_id)
        .order_by(Evidence.uploaded_at.desc(), Evidence.id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.post("/complaints/{case_id}/evidence", response_model=EvidenceItem, status_code=201)
async def upload_evidence(
    case_id: UUID, request: Request, user: CurrentUser, database: Database, settings: AppSettings
):
    await run_in_threadpool(owned_complaint, database, user.id, case_id)
    name = evidence_name(request)
    expected_size = declared_size(request, settings.max_evidence_bytes)
    await run_in_threadpool(collect_discarded_files, database, settings.private_storage_root)
    stored = StoredFile(state="reserved", claim_until=utc_now() + timedelta(minutes=5))
    database.add(stored)
    await run_in_threadpool(database.commit)
    key = stored.key
    try:
        stored = await run_in_threadpool(lock_upload, database, key)
        size, digest = await write_upload(request, settings, key)
        if expected_size is not None and expected_size != size:
            raise HTTPException(400, "Upload was incomplete. Select the file and try again.")
        return await run_in_threadpool(
            finalize_upload, database, settings, user, case_id, stored, name, size, digest
        )
    except (ClientDisconnect, TimeoutError, HTTPException, InvalidEvidence, OSError, SQLAlchemyError) as error:
        await run_in_threadpool(database.rollback)
        await run_in_threadpool(
            collect_discarded_files, database, settings.private_storage_root, failed_upload=key
        )
        if isinstance(error, InvalidEvidence):
            raise HTTPException(415, str(error)) from error
        if isinstance(error, (ClientDisconnect, TimeoutError)):
            raise HTTPException(408, "Upload was interrupted. Select the file and try again.") from error
        if isinstance(error, OSError):
            raise HTTPException(503, "Private file storage is unavailable. Try again.") from error
        raise


@router.get("/evidence/{evidence_id}", response_model=EvidenceItem)
def get_evidence(evidence_id: UUID, user: CurrentUser, database: Database):
    return owned_evidence(database, user, evidence_id)


@router.get("/evidence/{evidence_id}/preview")
def preview_evidence(
    evidence_id: UUID,
    user: CurrentUser,
    database: Database,
    settings: AppSettings,
    page: Annotated[int, Query(ge=1)] = 1,
):
    evidence = owned_evidence(database, user, evidence_id)
    if page > evidence.preview_pages:
        raise HTTPException(404, "Preview page not found.")
    try:
        content, mime_type = render_preview(
            private_path(settings.private_storage_root, evidence.storage_key), evidence.mime_type, page
        )
    except FileNotFoundError as error:
        raise HTTPException(503, "This file is temporarily unavailable. Try again.") from error
    except (*PARSER_ERRORS, OSError) as error:
        raise HTTPException(422, "Preview could not be generated. Try again or upload another copy.") from error
    return Response(
        content,
        media_type=mime_type,
        headers={"Content-Security-Policy": "default-src 'none'; sandbox"},
    )


@router.post("/evidence/{evidence_id}/extract-page")
def extract_evidence_page(
    evidence_id: UUID,
    user: CurrentUser,
    database: Database,
    settings: AppSettings,
    page: Annotated[int, Query(ge=1)] = 1,
):
    evidence = owned_evidence(database, user, evidence_id)
    if page > evidence.preview_pages:
        raise HTTPException(404, "Evidence page not found.")
    try:
        text, method = extract_page(
            private_path(settings.private_storage_root, evidence.storage_key), evidence.mime_type, page
        )
    except OCRUnavailable as error:
        raise HTTPException(503, "OCR is unavailable. Check the OCR installation and try again.") from error
    except FileNotFoundError as error:
        raise HTTPException(503, "This file is temporarily unavailable. Try again.") from error
    except (*PARSER_ERRORS, OSError) as error:
        raise HTTPException(422, "Text could not be extracted. Try a clearer copy.") from error
    return {"evidence_id": evidence_id, "page": page, "method": method, "text": text}


@router.delete("/evidence/{evidence_id}", status_code=204)
def delete_evidence(evidence_id: UUID, user: CurrentUser, database: Database, settings: AppSettings):
    evidence = owned_evidence(database, user, evidence_id)
    complaint = owned_complaint(database, user.id, evidence.complaint_id, lock=True)
    evidence = owned_evidence(database, user, evidence_id)
    stored = database.get(StoredFile, evidence.storage_key)
    if stored is None:
        raise HTTPException(503, "Private file storage is unavailable. Try again.")
    stored.state = "discard"
    database.delete(evidence)
    record_event(database, complaint, "evidence_removed")
    database.commit()
    collect_discarded_files(database, settings.private_storage_root)
    return Response(status_code=204)
