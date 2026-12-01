import os
from pathlib import Path
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import StoredFile
from app.security import utc_now


def private_path(root: Path, key: UUID) -> Path:
    return root / key.hex


def staging_path(root: Path, key: UUID) -> Path:
    return root / f"{key.hex}.part"


def publish_staged_file(root: Path, key: UUID) -> None:
    staging_path(root, key).replace(private_path(root, key))
    sync_directory(root)


def sync_directory(root: Path) -> None:
    if hasattr(os, "O_DIRECTORY") and root.is_dir():
        directory = os.open(root, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def collect_discarded_files(
    database: Session, root: Path, *, failed_upload: UUID | None = None, discard_keys: list[UUID] | None = None
) -> None:
    """Remove unreferenced files and retain rows for retry if storage is unavailable."""
    if discard_keys is not None:
        eligible = and_(StoredFile.key.in_(discard_keys), StoredFile.state == "discard")
    elif failed_upload:
        eligible = and_(StoredFile.key == failed_upload, StoredFile.state == "reserved")
    else:
        eligible = or_(
            StoredFile.state == "discard",
            and_(StoredFile.state == "reserved", StoredFile.claim_until <= utc_now()),
        )
    try:
        files = database.scalars(
            select(StoredFile)
            .where(eligible)
            .order_by(StoredFile.claim_until)
            .limit(100)
            .with_for_update(skip_locked=True)
        ).all()
        for stored in files:
            try:
                staging_path(root, stored.key).unlink(missing_ok=True)
                private_path(root, stored.key).unlink(missing_ok=True)
                sync_directory(root)
            except OSError:
                continue
            database.delete(stored)
        database.commit()
    except SQLAlchemyError:
        database.rollback()
