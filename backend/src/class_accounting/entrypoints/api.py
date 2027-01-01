"""The JSON API. Each route parses its input, runs one use case and returns a view."""

import hmac
from datetime import UTC, datetime
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

from aws_lambda_powertools.event_handler import APIGatewayHttpResolver, Response
from aws_lambda_powertools.event_handler.middlewares import NextMiddleware
from aws_lambda_powertools.shared.cookies import Cookie, SameSite

from class_accounting.adapters.db.database import Database
from class_accounting.application.courses import CourseInput, add_course, edit_course
from class_accounting.application.people import PersonInput, add_person, edit_person
from class_accounting.application.ports import IdentityProvider, SignInAttempt
from class_accounting.application.sign_in import (
    SESSION_LENGTH,
    current_person,
    new_attempt,
    sign_in,
    sign_out,
)
from class_accounting.domain.errors import (
    DomainError,
    NotAllowed,
    NotFound,
    NotSignedIn,
    SignInProblem,
)
from class_accounting.entrypoints.json_data import parse, to_json
from class_accounting.entrypoints.views import CourseView, ErrorView, PersonView

SESSION_COOKIE = "session"
ATTEMPT_COOKIE = "sign_in_attempt"
_ATTEMPT_SECONDS = 600
_PUBLIC_PATHS = frozenset({"/api/auth/sign-in", "/api/auth/callback"})


def _status(error: DomainError) -> HTTPStatus:
    match error:
        case NotSignedIn():
            return HTTPStatus.UNAUTHORIZED
        case NotAllowed():
            return HTTPStatus.FORBIDDEN
        case NotFound():
            return HTTPStatus.NOT_FOUND
        case _:
            return HTTPStatus.UNPROCESSABLE_ENTITY


def _json(value: object, status: HTTPStatus = HTTPStatus.OK) -> Response[str]:
    return Response(
        status_code=status.value,
        content_type="application/json",
        body=to_json(value),
        headers={"Cache-Control": "no-store"},
    )


def _redirect(location: str, *cookies: Cookie) -> Response[str]:
    return Response(
        status_code=HTTPStatus.FOUND.value,
        headers={"Location": location, "Cache-Control": "no-store"},
        cookies=list(cookies),
        body="",
    )


def session_cookie(token: str, *, secure: bool) -> Cookie:
    return Cookie(
        name=SESSION_COOKIE,
        value=token,
        path="/",
        secure=secure,
        http_only=True,
        max_age=int(SESSION_LENGTH.total_seconds()),
        same_site=SameSite.LAX_MODE,
    )


def create_api(
    database: Database, identity_provider: IdentityProvider, app_url: str
) -> APIGatewayHttpResolver:
    app = APIGatewayHttpResolver()
    secure = app_url.startswith("https://")

    def cookie(name: str) -> str | None:
        jar = SimpleCookie()
        for raw in app.current_event.raw_event.get("cookies") or []:
            try:
                jar.load(raw)
            except CookieError:
                continue
        return jar[name].value if name in jar else None

    def expired(name: str, path: str) -> Cookie:
        return Cookie(
            name=name,
            value="",
            path=path,
            secure=secure,
            http_only=True,
            # Powertools leaves out a max age of 0, so the date does the work.
            expires=datetime(1970, 1, 1, tzinfo=UTC),
            same_site=SameSite.LAX_MODE,
        )

    def guard(app: APIGatewayHttpResolver, next_middleware: NextMiddleware) -> Response[Any]:
        """Every route needs a signed-in person with access, except the sign-in itself."""
        event = app.current_event
        if event.http_method != "GET" and event.headers.get("origin") != app_url:
            return _json(
                ErrorView(message="This request came from another site.", field=None),
                HTTPStatus.FORBIDDEN,
            )
        if event.path not in _PUBLIC_PATHS:
            with database.transaction() as store:
                person = current_person(store.sessions, cookie(SESSION_COOKIE), datetime.now(UTC))
            app.append_context(person=person)  # type: ignore[no-untyped-call]
        return next_middleware(app)

    app.use(middlewares=[guard])

    @app.exception_handler(DomainError)  # type: ignore[untyped-decorator]
    def domain_error(error: DomainError) -> Response[str]:
        return _json(ErrorView(message=error.message, field=error.field), _status(error))

    @app.get("/api/auth/sign-in")
    def start_sign_in() -> Response[str]:
        attempt = new_attempt()
        return _redirect(
            identity_provider.authorization_url(attempt),
            Cookie(
                name=ATTEMPT_COOKIE,
                value=f"{attempt.state}.{attempt.nonce}.{attempt.code_verifier}",
                path="/api/auth",
                secure=secure,
                http_only=True,
                max_age=_ATTEMPT_SECONDS,
                same_site=SameSite.LAX_MODE,
            ),
        )

    def finish_sign_in() -> str:
        not_confirmed = NotAllowed("Please try again.", SignInProblem.NOT_CONFIRMED)
        query = app.current_event.query_string_parameters
        secrets = (cookie(ATTEMPT_COOKIE) or "").split(".")
        if len(secrets) != 3 or not query.get("code"):
            raise not_confirmed
        attempt = SignInAttempt(state=secrets[0], nonce=secrets[1], code_verifier=secrets[2])
        if not hmac.compare_digest(attempt.state.encode(), query.get("state", "").encode()):
            raise not_confirmed
        identity = identity_provider.identify(query["code"], attempt)
        with database.transaction() as store:
            return sign_in(store.people, store.sessions, identity, datetime.now(UTC))

    @app.get("/api/auth/callback")
    def sign_in_callback() -> Response[str]:
        attempt_done = expired(ATTEMPT_COOKIE, "/api/auth")
        try:
            token = finish_sign_in()
        except NotAllowed as error:
            query = urlencode({"sign_in_problem": error.problem.value})
            return _redirect(f"{app_url}/?{query}", attempt_done)
        return _redirect(f"{app_url}/", session_cookie(token, secure=secure), attempt_done)

    @app.post("/api/auth/sign-out")
    def end_session() -> Response[str]:
        with database.transaction() as store:
            sign_out(store.sessions, cookie(SESSION_COOKIE))
        return Response(
            status_code=HTTPStatus.NO_CONTENT.value, cookies=[expired(SESSION_COOKIE, "/")]
        )

    @app.get("/api/me")
    def me() -> Response[str]:
        return _json(PersonView.of(app.context["person"]))

    @app.get("/api/people")
    def list_people() -> Response[str]:
        with database.transaction() as store:
            return _json(tuple(PersonView.of(person) for person in store.people.all()))

    @app.post("/api/people")
    def create_person() -> Response[str]:
        data = parse(PersonInput, app.current_event.decoded_body)
        with database.transaction() as store:
            person = add_person(store.people, data)
        return _json(PersonView.of(person), HTTPStatus.CREATED)

    @app.put("/api/people/<person_id>")
    def update_person(person_id: str) -> Response[str]:
        data = parse(PersonInput, app.current_event.decoded_body)
        with database.transaction() as store:
            person = edit_person(store.people, store.sessions, _id(person_id), data)
        return _json(PersonView.of(person))

    @app.get("/api/classes")
    def list_courses() -> Response[str]:
        with database.transaction() as store:
            return _json(tuple(CourseView.of(course) for course in store.courses.all()))

    @app.post("/api/classes")
    def create_course() -> Response[str]:
        data = parse(CourseInput, app.current_event.decoded_body)
        with database.transaction() as store:
            course = add_course(store.courses, data)
        return _json(CourseView.of(course), HTTPStatus.CREATED)

    @app.put("/api/classes/<course_id>")
    def update_course(course_id: str) -> Response[str]:
        data = parse(CourseInput, app.current_event.decoded_body)
        with database.transaction() as store:
            course = edit_course(store.courses, _id(course_id), data)
        return _json(CourseView.of(course))

    return app


def _id(text: str) -> UUID:
    try:
        return UUID(text)
    except ValueError:
        raise NotFound("This page does not exist.") from None
