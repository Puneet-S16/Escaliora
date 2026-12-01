"""Exercise the Phase 1 browser-facing HTTP entry point with synthetic accounts."""

import json
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

ORIGIN = "http://localhost:3000"
PASSWORD = "synthetic_smoke_password"


def request(client, route: str, method: str = "GET", body: dict | None = None):
    request = Request(
        ORIGIN + route,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
    )
    try:
        return client.open(request, timeout=10)
    except HTTPError as error:
        return error
    except URLError as error:
        raise SystemExit(f"Could not reach {ORIGIN} for {route}. Start the local Compose stack.") from error


def expect(client, route, status, method="GET", body=None) -> bytes:
    with request(client, route, method, body) as response:
        if response.status != status:
            raise SystemExit(f"{method} {route} returned {response.status}, expected {status}")
        return response.read()


def main() -> None:
    first = build_opener(HTTPCookieProcessor(CookieJar()))
    second = build_opener(HTTPCookieProcessor(CookieJar()))
    expect(first, "/health", 200)
    home = expect(first, "/", 200)
    assert b"ESCALIORA" in home
    expect(first, "/api/v1/auth/me", 401)
    email_one = f"smoke-{uuid4().hex}@example.com"
    email_two = f"smoke-{uuid4().hex}@example.com"
    one = {"email": email_one, "password": PASSWORD}
    two = {"email": email_two, "password": "second_smoke_password"}
    expect(first, "/api/v1/auth/signup", 201, "POST", one)
    account_two = json.loads(expect(second, "/api/v1/auth/signup", 201, "POST", two))
    expect(first, "/api/v1/auth/login", 401, "POST", {"email": email_two, "password": PASSWORD})
    requested_as_first = expect(first, f"/api/v1/auth/me?user_id={account_two['id']}", 200)
    assert json.loads(requested_as_first)["email"] == email_one
    expect(first, "/api/v1/auth/logout", 204, "POST")
    expect(first, "/api/v1/auth/me", 401)
    expect(first, "/api/v1/auth/login", 200, "POST", one)
    assert json.loads(expect(second, "/api/v1/auth/me", 200))["email"] == email_two
    print("Frontend health, signup, session isolation, logout and login passed.")


if __name__ == "__main__":
    main()
