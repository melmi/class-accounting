"""Runs the API on this computer, through the same event format Lambda receives.

Without Google credentials it offers a test sign-in that lists the registered people. That
sign-in lives only in this file, which the Lambda entry point never loads.
"""

import base64
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID

from aws_lambda_powertools.event_handler import APIGatewayHttpResolver

from class_accounting.adapters.db.database import Database
from class_accounting.adapters.google import GoogleIdentityProvider
from class_accounting.application.ports import Identity, IdentityProvider, SignInAttempt
from class_accounting.application.sign_in import start_session
from class_accounting.domain.errors import NotAllowed, SignInProblem
from class_accounting.entrypoints.api import create_api, session_cookie

LOCAL_DATABASE_URL = (
    "postgresql://postgres:postgres@localhost:5432/class_accounting?sslmode=disable"
)
_TEST_SIGN_IN = "/api/test-sign-in"


@dataclass(frozen=True, slots=True)
class TestSignIn:
    """Sends the browser to the page below instead of to Google."""

    def authorization_url(self, attempt: SignInAttempt) -> str:
        return _TEST_SIGN_IN

    def identify(self, code: str, attempt: SignInAttempt) -> Identity:
        raise NotAllowed("Use the test sign-in page.", SignInProblem.NOT_CONFIRMED)


def _test_sign_in_page(database: Database) -> str:
    with database.transaction() as store:
        people = store.people.all()
    links = "".join(
        f'<li><a href="{_TEST_SIGN_IN}?person={person.id}">{escape(person.name)}</a> '
        f"({', '.join(sorted(person.roles))})</li>"
        for person in people
    )
    empty = "<p>Nobody is registered yet. Run <code>npm run add-accountant</code> first.</p>"
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Test sign-in</title>'
        '<body style="font: 16px system-ui; margin: 3rem auto; max-width: 30rem">'
        "<h1>Test sign-in</h1><p>This page exists only on your computer.</p>"
        f"{f'<ul>{links}</ul>' if people else empty}</body></html>"
    )


def _redirect(location: str, cookies: list[str]) -> dict[str, Any]:
    return {"statusCode": 302, "headers": {"Location": location}, "cookies": cookies}


def test_sign_in(database: Database, app_url: str, person_id: str | None) -> dict[str, Any]:
    if person_id is None:
        headers = {"Content-Type": "text/html; charset=utf-8"}
        return {"statusCode": 200, "headers": headers, "body": _test_sign_in_page(database)}
    try:
        with database.transaction() as store:
            person = store.people.get(UUID(person_id))
            if person is None:
                return _redirect(_TEST_SIGN_IN, [])
            token = start_session(store.sessions, person, datetime.now(UTC))
    except NotAllowed as error:
        return _redirect(f"{app_url}/?sign_in_problem={error.problem.value}", [])
    return _redirect(f"{app_url}/", [str(session_cookie(token, secure=False))])


def lambda_event(method: str, target: str, headers: dict[str, str], body: bytes) -> dict[str, Any]:
    """An API Gateway HTTP API event (payload format 2.0)."""
    url = urlsplit(target)
    headers = {name.lower(): value for name, value in headers.items()}
    cookies = [part.strip() for part in headers.pop("cookie", "").split(";") if part.strip()]
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": url.path,
        "rawQueryString": url.query,
        "cookies": cookies,
        "headers": headers,
        "queryStringParameters": dict(parse_qsl(url.query, keep_blank_values=True)),
        "requestContext": {"http": {"method": method, "path": url.path}, "stage": "$default"},
        "body": base64.b64encode(body).decode(),
        "isBase64Encoded": True,
    }


def _handler(
    api: APIGatewayHttpResolver, database: Database, app_url: str, *, with_test_sign_in: bool
) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def _respond(self) -> None:
            body = self.rfile.read(int(self.headers.get("content-length") or 0))
            event = lambda_event(self.command, self.path, dict(self.headers.items()), body)
            if with_test_sign_in and event["rawPath"] == _TEST_SIGN_IN:
                person_id = event["queryStringParameters"].get("person")
                result = test_sign_in(database, app_url, person_id)
            else:
                result = api.resolve(event, None)  # type: ignore[arg-type]
            payload = (result.get("body") or "").encode()
            self.send_response(result["statusCode"])
            for name, value in result["headers"].items():
                self.send_header(name, value)
            for cookie in result.get("cookies") or []:
                self.send_header("Set-Cookie", cookie)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_PUT = _respond

    return Handler


def main() -> None:
    app_url = os.environ.get("APP_URL", "http://localhost:5173")
    database = Database(os.environ.get("DATABASE_URL", LOCAL_DATABASE_URL))
    client_id = os.environ.get("GOOGLE_CLIENT_ID")
    identity_provider: IdentityProvider = (
        GoogleIdentityProvider(
            client_id=client_id,
            client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
            redirect_uri=f"{app_url}/api/auth/callback",
        )
        if client_id
        else TestSignIn()
    )
    handler = _handler(
        create_api(database, identity_provider, app_url),
        database,
        app_url,
        with_test_sign_in=not client_id,
    )
    print(f"API ready with {'Google' if client_id else 'test'} sign-in. Open {app_url}", flush=True)
    HTTPServer(("127.0.0.1", 8000), handler).serve_forever()
