"""Maintenance-window backup and isolated PostgreSQL/private-file restore rehearsal."""

import argparse
import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

# Only live file hashes and aggregate table counts leave the verifier process.
VERIFY = """
import hashlib,json
from pathlib import Path
from sqlalchemy import create_engine,text
from app.config import database_url
from app.storage import private_path
from uuid import UUID
with create_engine(database_url()).connect() as db:
    tables=db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")).all()
    counts={name:db.scalar(text('SELECT count(*) FROM '+db.dialect.identifier_preparer.quote(name))) for name in tables}
    fingerprint=hashlib.sha256()
    for key,expected in db.execute(text("SELECT storage_key,sha256 FROM evidence ORDER BY id")):
        with private_path(Path('/var/lib/escaliora/private'),UUID(str(key))).open('rb') as stream:
            actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual != expected: raise SystemExit('Evidence hash mismatch')
        fingerprint.update(str(key).encode()+actual.encode())
    print(json.dumps({'counts':counts,'evidence_digest':fingerprint.hexdigest(),'revision':db.scalar(text('SELECT version_num FROM alembic_version'))}))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["backup", "verify-restore"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--compose", default="compose.yaml")
    parser.add_argument(
        "--project", required=True, help="Source Compose project; only the backup briefly stops its writers"
    )
    args = parser.parse_args()
    directory = args.directory.resolve()

    def command(project, *parts, **kwargs):
        return subprocess.run(
            ["docker", "compose", "-f", args.compose, "-p", project, *parts], check=True, **kwargs
        )

    def db(project, *parts, **kwargs):
        return command(project, "exec", "-T", "db", *parts, **kwargs)

    def helper(project, *parts, **kwargs):
        return command(project, "run", "--rm", "-T", "--no-deps", "api", *parts, **kwargs)

    def verify(project):
        return json.loads(helper(project, "python", "-c", VERIFY, stdout=subprocess.PIPE).stdout)

    def fingerprint(name):
        with (directory / name).open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    names = ["database.dump", "evidence.tar"]
    if args.operation == "backup":
        running = command(
            args.project, "ps", "--services", "--status", "running", capture_output=True, text=True
        ).stdout.split()
        if "db" not in running:
            raise SystemExit("Source database must be running.")
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        writers = [s for s in ["api", "worker"] if s in running]
        try:
            if writers:
                command(args.project, "stop", *writers)
            with (directory / names[0]).open("xb") as out:
                db(
                    args.project,
                    "sh",
                    "-ec",
                    'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner',
                    stdout=out,
                )
            with (directory / names[1]).open("xb") as out:
                helper(args.project, "tar", "-C", "/var/lib/escaliora", "-cf", "-", "private", stdout=out)
            manifest = {
                "created": datetime.now(UTC).isoformat(),
                "database": verify(args.project),
                "hashes": {n: fingerprint(n) for n in names},
            }
            (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        finally:
            if writers:
                command(args.project, "start", *writers)
    else:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if any(fingerprint(n) != manifest["hashes"][n] for n in names):
            raise SystemExit("Backup hash mismatch")
        project = "escaliora-restore-" + uuid4().hex
        try:
            command(project, "up", "-d", "--wait", "db")
            with (directory / names[0]).open("rb") as src:
                db(
                    project,
                    "sh",
                    "-ec",
                    'pg_restore --exit-on-error --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
                    stdin=src,
                )
            with (directory / names[1]).open("rb") as src:
                helper(project, "tar", "-C", "/var/lib/escaliora", "-xf", "-", stdin=src)
            if verify(project) != manifest["database"]:
                raise SystemExit("Restored counts, revision or evidence differ.")
            print("Restored schema revision, table counts and all original evidence hashes verified.")
        finally:
            command(project, "down", "--volumes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
