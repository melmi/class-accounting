import hashlib
import secrets
from datetime import datetime, timedelta

from class_accounting.application.ports import Identity, People, Sessions, SignInAttempt
from class_accounting.domain.errors import NotAllowed, NotSignedIn, SignInProblem
from class_accounting.domain.people import Person, Role, normalize_email

SESSION_LENGTH = timedelta(days=14)

# Teachers and students get their own access in a later stage.
ROLES_WITH_ACCESS = frozenset({Role.ACCOUNTANT})


def _hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def new_attempt() -> SignInAttempt:
    return SignInAttempt(
        state=secrets.token_urlsafe(32),
        nonce=secrets.token_urlsafe(32),
        code_verifier=secrets.token_urlsafe(64),
    )


def _require_access(person: Person) -> None:
    if not person.roles & ROLES_WITH_ACCESS:
        raise NotAllowed("Your account does not have access yet.", SignInProblem.NO_ACCESS)


def sign_in(people: People, sessions: Sessions, identity: Identity, now: datetime) -> str:
    """Start a session for a registered person and return its secret token."""
    person = people.by_google_subject(identity.subject)
    if person is None:
        person = people.by_email(normalize_email(identity.email))
        if person is None:
            raise NotAllowed("This Google account is not registered.", SignInProblem.NOT_REGISTERED)
        person = person.linked_to_google(identity.subject)
        people.save(person)
    return start_session(sessions, person, now)


def start_session(sessions: Sessions, person: Person, now: datetime) -> str:
    _require_access(person)
    sessions.remove_expired(now)
    token = secrets.token_urlsafe(32)
    sessions.add(_hash(token), person.id, now + SESSION_LENGTH)
    return token


def current_person(sessions: Sessions, token: str | None, now: datetime) -> Person:
    person = sessions.person(_hash(token), now) if token else None
    if person is None:
        raise NotSignedIn("Sign in to continue.")
    _require_access(person)
    return person


def sign_out(sessions: Sessions, token: str | None) -> None:
    if token:
        sessions.remove(_hash(token))
