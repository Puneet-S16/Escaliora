import json
from io import BytesIO
from uuid import UUID
from zipfile import ZipFile

from sqlalchemy.orm import Session
from test_cases_evidence import add_complaint, client, postgresql_url, send_file, signup, stack  # noqa: F401

from app.models import Evidence
from app.storage import private_path


def test_export_and_delete_only_own_data(client, stack):  # noqa: F811
    case = add_complaint(client)
    original = b"Private rehearsal document"
    evidence = send_file(client, case["id"], "receipt.txt", original).json()
    with Session(client.app.state.engine) as db:
        key = db.get(Evidence, UUID(evidence["id"])).storage_key
    location = private_path(stack.settings.private_storage_root, key)
    with stack.client() as other:
        assert other.get("/api/v1/account/export").status_code == 401
        signup(other)
        second = add_complaint(other)
        with ZipFile(BytesIO(client.get("/api/v1/account/export").content)) as archive:
            account = json.loads(archive.read("account.json"))
            assert [c["id"] for c in account["complaints"]] == [case["id"]]
            assert archive.read(account["complaints"][0]["evidence"][0]["archive_path"]) == original
            assert b"password_hash" not in archive.read("account.json")
        with ZipFile(BytesIO(other.get("/api/v1/account/export").content)) as archive:
            assert len(archive.namelist()) == 1
        assert (
            client.request("DELETE", "/api/v1/account", json={"password": "wrong-password"}).status_code == 403
        )
        assert location.is_file()
        from test_cases_evidence import PASSWORD

        assert client.request("DELETE", "/api/v1/account", json={"password": PASSWORD}).status_code == 204
        assert not location.exists()
        assert client.get("/api/v1/account/export").status_code == 401
        assert other.get("/api/v1/complaints/" + second["id"]).status_code == 200


def test_browser_cross_origin_policy(client):  # noqa: F811
    options = {
        "Origin": "https://testserver",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,x-evidence-name,x-evidence-size",
    }
    allowed = client.options("/api/v1/complaints", headers=options)
    assert allowed.headers["access-control-allow-origin"] == "https://testserver"
    assert allowed.headers["access-control-allow-credentials"] == "true"
    denied = client.options("/api/v1/complaints", headers={**options, "Origin": "https://unrelated.example"})
    assert denied.status_code == 400 and "access-control-allow-origin" not in denied.headers
    denied = client.post(
        "/api/v1/complaints", headers={"Origin": "https://unrelated.example"}, json={"title": "blocked"}
    )
    assert denied.status_code == 403


def test_production_requires_https_and_secure_session(stack):  # noqa: F811
    from dataclasses import replace

    import pytest

    settings = replace(stack.settings, app_env="production")
    assert settings.cookie_name == "__Host-escaliora_session"
    with pytest.raises(ValueError, match="HTTPS"):
        replace(settings, app_origin="http://app.example.test")
    with pytest.raises(ValueError, match="Secure"):
        replace(settings, secure_cookies=False)
