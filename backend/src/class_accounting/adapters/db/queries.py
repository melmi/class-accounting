"""Every SQL statement the app runs. `manage check` tests all of them against the schema."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from class_accounting.adapters.db.query import Command, Query


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonRow:
    id: UUID
    name: str
    email: str | None
    google_subject: str | None
    roles: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonIdRow:
    person_id: UUID


@dataclass(frozen=True, slots=True, kw_only=True)
class CourseRow:
    id: UUID
    name: str
    first_session_on: date
    first_session_number: int
    planned_sessions: int | None


ALL_PEOPLE = Query(
    """
    select p.id, p.name, p.email, p.google_subject, array_agg(r.role) as roles
    from person p
    join person_role r on r.person_id = p.id
    group by p.id
    order by lower(p.name), p.id
    """,
    PersonRow,
)

PERSON_BY_ID = Query(
    """
    select p.id, p.name, p.email, p.google_subject, array_agg(r.role) as roles
    from person p
    join person_role r on r.person_id = p.id
    where p.id = %(id)s
    group by p.id
    """,
    PersonRow,
)

PERSON_BY_EMAIL = Query(
    """
    select p.id, p.name, p.email, p.google_subject, array_agg(r.role) as roles
    from person p
    join person_role r on r.person_id = p.id
    where p.email = %(email)s
    group by p.id
    """,
    PersonRow,
)

PERSON_BY_GOOGLE_SUBJECT = Query(
    """
    select p.id, p.name, p.email, p.google_subject, array_agg(r.role) as roles
    from person p
    join person_role r on r.person_id = p.id
    where p.google_subject = %(google_subject)s
    group by p.id
    """,
    PersonRow,
)

PERSON_BY_SESSION = Query(
    """
    select p.id, p.name, p.email, p.google_subject, array_agg(r.role) as roles
    from user_session s
    join person p on p.id = s.person_id
    join person_role r on r.person_id = p.id
    where s.token_hash = %(token_hash)s and s.expires_at > %(now)s
    group by p.id
    """,
    PersonRow,
)

LOCK_ACCOUNTANTS = Query(
    """
    select person_id
    from person_role
    where role = 'accountant'
    order by person_id
    for update
    """,
    PersonIdRow,
)

INSERT_PERSON = Command(
    """
    insert into person (id, name, email, google_subject)
    values (%(id)s, %(name)s, %(email)s, %(google_subject)s)
    """
)

UPDATE_PERSON = Command(
    """
    update person
    set name = %(name)s, email = %(email)s, google_subject = %(google_subject)s
    where id = %(id)s
    """
)

REMOVE_OTHER_ROLES = Command(
    """
    delete from person_role
    where person_id = %(person_id)s and role <> all(%(roles)s::text[])
    """
)

ADD_MISSING_ROLES = Command(
    """
    insert into person_role (person_id, role)
    select %(person_id)s, unnest(%(roles)s::text[])
    on conflict do nothing
    """
)

INSERT_SESSION = Command(
    """
    insert into user_session (token_hash, person_id, expires_at)
    values (%(token_hash)s, %(person_id)s, %(expires_at)s)
    """
)

DELETE_SESSION = Command("delete from user_session where token_hash = %(token_hash)s")

DELETE_PERSON_SESSIONS = Command("delete from user_session where person_id = %(person_id)s")

DELETE_EXPIRED_SESSIONS = Command("delete from user_session where expires_at <= %(now)s")

ALL_COURSES = Query(
    """
    select id, name, first_session_on, first_session_number, planned_sessions
    from course
    order by lower(name)
    """,
    CourseRow,
)

COURSE_BY_ID = Query(
    """
    select id, name, first_session_on, first_session_number, planned_sessions
    from course
    where id = %(id)s
    """,
    CourseRow,
)

COURSE_BY_NAME = Query(
    """
    select id, name, first_session_on, first_session_number, planned_sessions
    from course
    where lower(name) = lower(%(name)s)
    """,
    CourseRow,
)

INSERT_COURSE = Command(
    """
    insert into course (id, name, first_session_on, first_session_number, planned_sessions)
    values (
        %(id)s, %(name)s, %(first_session_on)s, %(first_session_number)s, %(planned_sessions)s
    )
    """
)

UPDATE_COURSE = Command(
    """
    update course
    set name = %(name)s,
        first_session_on = %(first_session_on)s,
        first_session_number = %(first_session_number)s,
        planned_sessions = %(planned_sessions)s
    where id = %(id)s
    """
)
