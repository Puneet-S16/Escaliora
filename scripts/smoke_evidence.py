"""Validate complaint and evidence persistence through a real Compose restart."""

import argparse
import hashlib
import json
import subprocess
import time
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4


def request(
    client, origin, method, route, expected, *, payload=None, attachment: tuple[str, bytes] | None = None
):
    headers = {"Origin": origin}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode()
    if attachment:
        filename, body = attachment
        headers.update(
            {
                "Content-Type": "application/octet-stream",
                "X-Evidence-Name": quote(filename, safe=""),
                "X-Evidence-Size": str(len(body)),
            }
        )
    query = Request(origin + route, method=method, headers=headers, data=body)
    try:
        response = client.open(query, timeout=10)
    except HTTPError as error:
        response = error
    except URLError as error:
        raise SystemExit(f"{method} {route} could not reach the Compose app.") from error
    with response:
        if response.status != expected:
            raise SystemExit(f"{method} {route} returned {response.status}; expected {expected}.")
        return response.read()


def restart_compose(project: str) -> None:
    commands = ["docker", "compose", "-p", project]
    subprocess.run([*commands, "restart", "db", "api"], check=True)
    subprocess.run([*commands, "up", "--wait", "--wait-timeout", "100"], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default="escaliora")
    parser.add_argument("--origin", default="http://localhost:3000")
    parser.add_argument("--max-bytes", default=20 * 1024 * 1024, type=int)
    args = parser.parse_args()
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    origin = args.origin
    request(
        client,
        origin,
        "POST",
        "/api/v1/auth/signup",
        201,
        payload={
            "email": f"smoke-{uuid4().hex}@example.com",
            "password": "synthetic_receipt_smoke_password",
        },
    )
    created = json.loads(
        request(
            client,
            origin,
            "POST",
            "/api/v1/complaints",
            201,
            payload={
                "title": "Synthetic restart case",
                "company_reference": "RESTART-REFERENCE",
                "provider": {"name": "Synthetic Company"},
                "transaction": {"amount_paid": "420.25", "reference": "TX-04"},
                "deadline": {"due_at": "2026-12-02T10:00:00+05:30"},
            },
        )
    )
    case = f"/api/v1/complaints/{created['id']}"
    evidence_index = f"{case}/evidence"
    content = b"Synthetic invoice content"
    attached = json.loads(
        request(client, origin, "POST", evidence_index, 201, attachment=("invoice.txt", content))
    )
    evidence = f"/api/v1/evidence/{attached['id']}"
    assert attached["sha256"] == hashlib.sha256(content).hexdigest()
    request(client, origin, "POST", evidence_index, 415, attachment=("invalid.pdf", content))
    request(
        client, origin, "POST", evidence_index, 413, attachment=("oversize.txt", b"x" * (args.max_bytes + 1))
    )
    if args.max_bytes > 11 * 1024 * 1024:
        large = b"x" * (11 * 1024 * 1024)
        large_item = json.loads(
            request(client, origin, "POST", evidence_index, 201, attachment=("large_valid.txt", large))
        )
        assert large_item["sha256"] == hashlib.sha256(large).hexdigest()
        request(client, origin, "DELETE", f"/api/v1/evidence/{large_item['id']}", 204)
    assert json.loads(request(client, origin, "GET", evidence_index, 200)) == [attached]

    restart_compose(args.project)
    for attempt in range(12):
        try:
            restored = json.loads(request(client, origin, "GET", case, 200))
            break
        except SystemExit:
            if attempt == 11:
                raise
            time.sleep(1)
    assert restored["company_reference"] == "RESTART-REFERENCE"
    assert restored["transaction"]["amount_paid"] == "420.25"
    assert restored["deadline"]["due_at"] == "2026-12-02T04:30:00Z"
    assert json.loads(request(client, origin, "GET", evidence_index, 200)) == [attached]
    assert request(client, origin, "GET", f"{evidence}/preview", 200) == content
    timeline = json.loads(request(client, origin, "GET", f"{case}/timeline", 200))
    kinds = {event["kind"] for event in timeline}
    assert {"complaint_created", "evidence_added"} <= kinds
    request(client, origin, "DELETE", f"{case}", 204)
    request(client, origin, "GET", f"{evidence}/preview", 404)
    print("Complaint, deadline, session, evidence hash and private preview survived the Compose restart.")
    print("Invalid and oversized uploads were rejected. Authorized deletion passed.")


if __name__ == "__main__":
    main()
