from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection

from class_accounting.adapters.db import queries
from class_accounting.adapters.db.query import execute, fetch_all, fetch_one
from class_accounting.domain.courses import Course
from class_accounting.domain.people import Person, Role


def _person(row: queries.PersonRow) -> Person:
    return Person(
        id=row.id,
        name=row.name,
        email=row.email,
        google_subject=row.google_subject,
        roles=frozenset(Role(role) for role in row.roles),
    )


def _course(row: queries.CourseRow) -> Course:
    return Course(**asdict(row))


@dataclass(frozen=True, slots=True)
class PostgresPeople:
    connection: Connection[Any]

    def all(self) -> tuple[Person, ...]:
        return tuple(_person(row) for row in fetch_all(self.connection, queries.ALL_PEOPLE))

    def get(self, person_id: UUID) -> Person | None:
        row = fetch_one(self.connection, queries.PERSON_BY_ID, {"id": person_id})
        return _person(row) if row else None

    def by_email(self, email: str) -> Person | None:
        row = fetch_one(self.connection, queries.PERSON_BY_EMAIL, {"email": email})
        return _person(row) if row else None

    def by_google_subject(self, subject: str) -> Person | None:
        params = {"google_subject": subject}
        row = fetch_one(self.connection, queries.PERSON_BY_GOOGLE_SUBJECT, params)
        return _person(row) if row else None

    def lock_accountants(self) -> frozenset[UUID]:
        rows = fetch_all(self.connection, queries.LOCK_ACCOUNTANTS)
        return frozenset(row.person_id for row in rows)

    def add(self, person: Person) -> None:
        execute(self.connection, queries.INSERT_PERSON, self._columns(person))
        self._save_roles(person)

    def save(self, person: Person) -> None:
        execute(self.connection, queries.UPDATE_PERSON, self._columns(person))
        self._save_roles(person)

    def _columns(self, person: Person) -> dict[str, object]:
        return {
            "id": person.id,
            "name": person.name,
            "email": person.email,
            "google_subject": person.google_subject,
        }

    def _save_roles(self, person: Person) -> None:
        params = {"person_id": person.id, "roles": sorted(role.value for role in person.roles)}
        execute(self.connection, queries.REMOVE_OTHER_ROLES, params)
        execute(self.connection, queries.ADD_MISSING_ROLES, params)


@dataclass(frozen=True, slots=True)
class PostgresCourses:
    connection: Connection[Any]

    def all(self) -> tuple[Course, ...]:
        return tuple(_course(row) for row in fetch_all(self.connection, queries.ALL_COURSES))

    def get(self, course_id: UUID) -> Course | None:
        row = fetch_one(self.connection, queries.COURSE_BY_ID, {"id": course_id})
        return _course(row) if row else None

    def by_name(self, name: str) -> Course | None:
        row = fetch_one(self.connection, queries.COURSE_BY_NAME, {"name": name})
        return _course(row) if row else None

    def add(self, course: Course) -> None:
        execute(self.connection, queries.INSERT_COURSE, asdict(course))

    def save(self, course: Course) -> None:
        execute(self.connection, queries.UPDATE_COURSE, asdict(course))


@dataclass(frozen=True, slots=True)
class PostgresSessions:
    connection: Connection[Any]

    def add(self, token_hash: bytes, person_id: UUID, expires_at: datetime) -> None:
        params = {"token_hash": token_hash, "person_id": person_id, "expires_at": expires_at}
        execute(self.connection, queries.INSERT_SESSION, params)

    def person(self, token_hash: bytes, now: datetime) -> Person | None:
        params = {"token_hash": token_hash, "now": now}
        row = fetch_one(self.connection, queries.PERSON_BY_SESSION, params)
        return _person(row) if row else None

    def remove(self, token_hash: bytes) -> None:
        execute(self.connection, queries.DELETE_SESSION, {"token_hash": token_hash})

    def remove_for_person(self, person_id: UUID) -> None:
        execute(self.connection, queries.DELETE_PERSON_SESSIONS, {"person_id": person_id})

    def remove_expired(self, now: datetime) -> None:
        execute(self.connection, queries.DELETE_EXPIRED_SESSIONS, {"now": now})
