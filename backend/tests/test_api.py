import psycopg
import pytest
from conftest import APP_URL, Browser

from class_accounting.domain.people import Role

COURSE = {
    "name": "World History",
    "first_session_on": "2027-01-02",
    "first_session_number": 125,
    "planned_sessions": None,
}


def test_sign_in_and_out(browser, register):
    register("Ada", "ada@example.com", Role.ACCOUNTANT, Role.STUDENT)
    assert browser.request("GET", "/api/me").status == 401

    reply = browser.sign_in("Ada@Example.com")
    assert (reply.status, reply.headers["Location"]) == (302, f"{APP_URL}/")
    session = next(c for c in reply.cookies if c.startswith("session="))
    assert "HttpOnly" in session and "SameSite=Lax" in session

    me = browser.request("GET", "/api/me")
    assert me.status == 200
    assert (me.json["name"], me.json["roles"]) == ("Ada", ["accountant", "student"])

    old_session = dict(browser.cookies)
    assert browser.request("POST", "/api/auth/sign-out").status == 204
    assert "session" not in browser.cookies
    browser.cookies = old_session
    assert browser.request("GET", "/api/me").status == 401


@pytest.mark.parametrize(
    ("email", "problem"),
    [("stranger@example.com", "not_registered"), ("tom@example.com", "no_access")],
)
def test_sign_in_is_refused(browser, register, email, problem):
    register("Tom", "tom@example.com", Role.TEACHER)
    reply = browser.sign_in(email)
    assert reply.headers["Location"] == f"{APP_URL}/?sign_in_problem={problem}"
    assert "session" not in browser.cookies


def test_email_taken_over_by_another_google_account_is_refused(accountant, api):
    reply = Browser(api).sign_in("ada@example.com", subject="someone-else")
    assert "different_account" in reply.headers["Location"]


def test_google_account_keeps_working_after_its_address_changes(browser, register):
    register("Ada", "ada@example.com", Role.ACCOUNTANT)
    browser.sign_in("ada@example.com", subject="g-1")
    assert (
        browser.sign_in("renamed@example.com", subject="g-1").headers["Location"] == f"{APP_URL}/"
    )


def test_callback_needs_the_browser_that_started(browser, register):
    register("Ada", "ada@example.com", Role.ACCOUNTANT)
    for target in ("?code=a|ada@example.com&state=x", "?state=x", ""):
        browser.request("GET", "/api/auth/sign-in")
        reply = browser.request("GET", f"/api/auth/callback{target}")
        assert "not_confirmed" in reply.headers["Location"]
    assert "session" not in browser.cookies


def test_expired_session_is_refused(accountant, database_url):
    with psycopg.connect(database_url) as connection:
        connection.execute("update user_session set expires_at = now() - interval '1 second'")
    assert accountant.request("GET", "/api/me").status == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/me"),
        ("GET", "/api/people"),
        ("POST", "/api/people"),
        ("PUT", "/api/people/x"),
        ("GET", "/api/classes"),
        ("POST", "/api/classes"),
        ("PUT", "/api/classes/x"),
    ],
)
def test_everything_needs_a_sign_in(browser, method, path):
    assert browser.request(method, path, {}).status == 401


@pytest.mark.parametrize("origin", [None, "https://evil.example"])
def test_changes_from_other_sites_are_refused(accountant, origin):
    reply = accountant.request("POST", "/api/classes", COURSE, origin=origin)
    assert reply.status == 403
    assert accountant.request("GET", "/api/classes").json == []


def test_add_and_edit_a_person(accountant):
    grace = {"name": " Grace ", "email": "", "roles": ["student"]}
    created = accountant.request("POST", "/api/people", grace)
    assert created.status == 201
    assert (created.json["name"], created.json["email"]) == ("Grace", None)

    edited = accountant.request(
        "PUT",
        f"/api/people/{created.json['id']}",
        {"name": "Grace", "email": "Grace@Example.com", "roles": ["teacher", "student"]},
    )
    assert edited.status == 200
    people = accountant.request("GET", "/api/people").json
    assert [(p["name"], p["email"], p["roles"]) for p in people] == [
        ("Ada", "ada@example.com", ["accountant", "student"]),
        ("Grace", "grace@example.com", ["teacher", "student"]),
    ]


def test_two_people_cannot_share_an_email(accountant):
    copy = {"name": "Copy", "email": "ADA@example.com", "roles": ["student"]}
    reply = accountant.request("POST", "/api/people", copy)
    assert (reply.status, reply.json["field"]) == (422, "email")


def test_the_last_accountant_cannot_be_removed(accountant):
    me = accountant.request("GET", "/api/me").json
    student = {"name": "Ada", "email": me["email"], "roles": ["student"]}
    reply = accountant.request("PUT", f"/api/people/{me['id']}", student)
    assert (reply.status, reply.json["field"]) == (422, "roles")

    accountant.request(
        "POST", "/api/people", {"name": "Bo", "email": "bo@example.com", "roles": ["accountant"]}
    )
    assert accountant.request("PUT", f"/api/people/{me['id']}", student).status == 200
    assert accountant.request("GET", "/api/me").status == 403


def test_changing_an_email_signs_that_person_out(accountant):
    me = accountant.request("GET", "/api/me").json
    changed = {"name": "Ada", "email": "new@example.com", "roles": ["accountant"]}
    assert accountant.request("PUT", f"/api/people/{me['id']}", changed).status == 200
    assert accountant.request("GET", "/api/me").status == 401


def test_add_and_edit_a_class(accountant):
    created = accountant.request("POST", "/api/classes", COURSE)
    assert created.status == 201
    assert (created.json["weekday"], created.json["planned_sessions"]) == ("Saturday", None)

    changes = COURSE | {"name": "Freud", "planned_sessions": 4}
    path = f"/api/classes/{created.json['id']}"
    assert accountant.request("PUT", path, changes).status == 200
    (listed,) = accountant.request("GET", "/api/classes").json
    assert (listed["name"], listed["planned_sessions"]) == ("Freud", 4)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"name": "world history "}, "name"),
        ({"name": "  "}, "name"),
        ({"name": None}, "name"),
        ({"name": "x" * 201}, "name"),
        ({"first_session_on": "soon"}, "first_session_on"),
        ({"first_session_number": "1"}, "first_session_number"),
        ({"first_session_number": True}, "first_session_number"),
        ({"first_session_number": 10**12}, "first_session_number"),
        ({"planned_sessions": 0}, "planned_sessions"),
    ],
)
def test_invalid_class(accountant, change, field):
    accountant.request("POST", "/api/classes", COURSE)
    reply = accountant.request("POST", "/api/classes", COURSE | {"name": "New"} | change)
    assert (reply.status, reply.json["field"]) == (422, field)


def test_malformed_requests(accountant):
    assert accountant.request("POST", "/api/classes", [1]).status == 422
    assert accountant.request("POST", "/api/classes").status == 422
    missing = {key: value for key, value in COURSE.items() if key != "name"}
    assert accountant.request("POST", "/api/classes", missing).json["field"] == "name"
    assert accountant.request("PUT", "/api/classes/not-an-id", COURSE).status == 404
    unknown = "/api/classes/00000000-0000-0000-0000-000000000000"
    assert accountant.request("PUT", unknown, COURSE).status == 404
