import json
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlsplit

import psycopg
import pytest
from aws_lambda_powertools.event_handler import APIGatewayHttpResolver

from class_accounting.adapters.db.database import Database
from class_accounting.adapters.db.migrations import apply_migrations, temporary_database
from class_accounting.application.people import PersonInput, add_person
from class_accounting.application.ports import Identity, SignInAttempt
from class_accounting.domain.people import Person, Role
from class_accounting.entrypoints.api import create_api
from class_accounting.entrypoints.local_api import LOCAL_DATABASE_URL, lambda_event

APP_URL = "http://localhost:5173"


@pytest.fixture(scope="session")
def server_url() -> str:
    return os.environ.get("DATABASE_URL", LOCAL_DATABASE_URL)


@pytest.fixture(scope="session")
def database_url(server_url: str) -> Iterator[str]:
    with temporary_database(server_url) as url:
        apply_migrations(url)
        yield url


@pytest.fixture
def database(database_url: str) -> Iterator[Database]:
    with psycopg.connect(database_url) as connection:
        connection.execute("truncate person, course cascade")
    database = Database(database_url)
    yield database
    database.close()


@dataclass(frozen=True)
class FakeGoogle:
    """Accepts a code of the form `subject|email`, the way Google would after a sign-in."""

    def authorization_url(self, attempt: SignInAttempt) -> str:
        return f"https://google.test/?state={attempt.state}"

    def identify(self, code: str, attempt: SignInAttempt) -> Identity:
        subject, email = code.split("|")
        return Identity(subject=subject, email=email)


@dataclass(frozen=True)
class Reply:
    status: int
    headers: dict[str, str]
    cookies: list[str]
    text: str

    @property
    def json(self):
        return json.loads(self.text)


@dataclass
class Browser:
    """Talks to the API as a browser would, keeping its cookies."""

    api: APIGatewayHttpResolver
    cookies: dict[str, str] = field(default_factory=dict)

    def request(self, method: str, target: str, body=None, origin: str | None = APP_URL) -> Reply:
        headers = {"Cookie": "; ".join(f"{name}={value}" for name, value in self.cookies.items())}
        if origin:
            headers["Origin"] = origin
        raw = b"" if body is None else json.dumps(body).encode()
        result = self.api.resolve(lambda_event(method, target, headers, raw), None)
        for cookie in result.get("cookies", []):
            pair, *attributes = cookie.split("; ")
            name, _, value = pair.partition("=")
            if any(a.startswith("Expires=Thu, 01 Jan 1970") for a in attributes):
                self.cookies.pop(name, None)
            else:
                self.cookies[name] = value
        return Reply(
            result["statusCode"], result["headers"], result.get("cookies", []), result["body"] or ""
        )

    def sign_in(self, email: str, subject: str | None = None) -> Reply:
        start = self.request("GET", "/api/auth/sign-in")
        state = parse_qs(urlsplit(start.headers["Location"]).query)["state"][0]
        code = f"{subject or email}|{email}"
        return self.request("GET", f"/api/auth/callback?code={code}&state={state}")


@pytest.fixture
def api(database: Database) -> APIGatewayHttpResolver:
    return create_api(database, FakeGoogle(), APP_URL)


@pytest.fixture
def browser(api: APIGatewayHttpResolver) -> Browser:
    return Browser(api)


@pytest.fixture
def register(database: Database):
    def register(name: str, email: str | None, *roles: Role) -> Person:
        with database.transaction() as store:
            return add_person(store.people, PersonInput(name=name, email=email, roles=roles))

    return register


@pytest.fixture
def accountant(browser: Browser, register) -> Browser:
    register("Ada", "ada@example.com", Role.ACCOUNTANT, Role.STUDENT)
    browser.sign_in("ada@example.com")
    return browser
