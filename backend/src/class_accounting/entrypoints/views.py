"""The shapes the React app receives."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from class_accounting.domain.courses import Course
from class_accounting.domain.people import Person, Role


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonView:
    id: UUID
    name: str
    email: str | None
    roles: tuple[Role, ...]

    @staticmethod
    def of(person: Person) -> "PersonView":
        return PersonView(
            id=person.id,
            name=person.name,
            email=person.email,
            roles=tuple(role for role in Role if role in person.roles),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class CourseView:
    id: UUID
    name: str
    weekday: str
    first_session_on: date
    first_session_number: int
    planned_sessions: int | None

    @staticmethod
    def of(course: Course) -> "CourseView":
        return CourseView(
            id=course.id,
            name=course.name,
            weekday=course.weekday,
            first_session_on=course.first_session_on,
            first_session_number=course.first_session_number,
            planned_sessions=course.planned_sessions,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ErrorView:
    message: str
    field: str | None
