"""Private account archive and password-confirmed account erasure."""

import json
from pathlib import Path
from tempfile import TemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import APIRouter, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, update

from app import models as m
from app.cases import ComplaintView
from app.dependencies import AppSettings, CurrentUser, Database
from app.security import password_matches
from app.storage import collect_discarded_files, private_path

router = APIRouter(prefix="/account", tags=["account"])


class DeleteAccount(BaseModel):
    password: SecretStr = Field(min_length=1, max_length=256)


def fields(row, omitted=()):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in omitted}


@router.get("/export")
def export_account(user: CurrentUser, database: Database, settings: AppSettings):
    archive = TemporaryFile()
    try:
        with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
            cases = []
            for case in database.scalars(
                select(m.Complaint)
                .where(m.Complaint.owner_id == user.id)
                .order_by(m.Complaint.id)
                .with_for_update()
            ):
                item = ComplaintView.model_validate(case).model_dump(mode="json")
                for table in (m.TimelineEvent, m.Notification, m.AnalysisRequest, m.Submission, m.NchKit):
                    rows = database.scalars(select(table).where(table.complaint_id == case.id))
                    item[table.__tablename__] = [fields(row, {"approval", "confirmed_version"}) for row in rows]
                item["evidence"] = []
                for row in database.scalars(select(m.Evidence).where(m.Evidence.complaint_id == case.id)):
                    name = f"evidence/{row.id}{Path(row.name).suffix}"
                    bundle.write(private_path(settings.private_storage_root, row.storage_key), name)
                    item["evidence"].append({**fields(row, {"storage_key"}), "archive_path": name})
                evidence_ids = select(m.Evidence.id).where(m.Evidence.complaint_id == case.id)
                for table in (m.ExtractedFact, m.AnalysisOCRPage):
                    item[table.__tablename__] = [
                        fields(row)
                        for row in database.scalars(select(table).where(table.evidence_id.in_(evidence_ids)))
                    ]
                item["draft_versions"] = [
                    fields(row, {"snapshot"})
                    for row in database.scalars(
                        select(m.DraftVersion).where(m.DraftVersion.complaint_id == case.id)
                    )
                ]
                cases.append(item)
            manifest = {
                "email": user.email,
                "created_at": user.created_at,
                "complaints": cases,
                "filing_documents": "Use the version-approved package download in each complaint.",
            }
            bundle.writestr(
                "account.json", json.dumps(jsonable_encoder(manifest), ensure_ascii=False, indent=2)
            )
        archive.seek(0)
    except OSError as error:
        archive.close()
        raise HTTPException(503, "Evidence storage unavailable. Retry your export.") from error
    except BaseException:
        archive.close()
        raise

    def chunks():
        with archive:
            while data := archive.read(65536):
                yield data

    return StreamingResponse(
        chunks(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="escaliora-account.zip"'},
    )


@router.delete("", status_code=204)
def delete_account(data: DeleteAccount, user: CurrentUser, database: Database, settings: AppSettings):
    if not password_matches(data.password.get_secret_value(), user.password_hash):
        raise HTTPException(403, "Check your password.")
    database.execute(select(m.User.id).where(m.User.id == user.id).with_for_update())
    ids = database.scalars(
        select(m.Complaint.id).where(m.Complaint.owner_id == user.id).order_by(m.Complaint.id).with_for_update()
    ).all()
    keys = database.scalars(select(m.Evidence.storage_key).where(m.Evidence.complaint_id.in_(ids))).all()
    database.execute(update(m.StoredFile).where(m.StoredFile.key.in_(keys)).values(state="discard"))
    database.delete(user)
    database.commit()
    for start in range(0, len(keys), 100):
        collect_discarded_files(database, settings.private_storage_root, discard_keys=keys[start : start + 100])
    response = Response(status_code=204)
    response.delete_cookie(
        settings.cookie_name, path="/", secure=settings.secure_cookies, httponly=True, samesite="lax"
    )
    return response
