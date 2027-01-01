from dataclasses import dataclass, replace
from datetime import date
from uuid import UUID

from class_accounting.domain.errors import DomainError


@dataclass(frozen=True, slots=True, kw_only=True)
class Course:
    """A weekly class. It meets on the weekday of its first session."""

    id: UUID
    name: str
    first_session_on: date
    # Classes that were already running keep counting from where they were.
    first_session_number: int
    # None means the class is open-ended.
    planned_sessions: int | None

    def __post_init__(self) -> None:
        if not self.name or self.name != self.name.strip():
            raise DomainError("Enter a name.", "name")
        if self.first_session_number < 1:
            raise DomainError("Session numbers start at 1.", "first_session_number")
        if self.planned_sessions is not None and self.planned_sessions < 1:
            raise DomainError("Plan at least one session.", "planned_sessions")

    @property
    def weekday(self) -> str:
        return self.first_session_on.strftime("%A")

    def edited(
        self,
        *,
        name: str,
        first_session_on: date,
        first_session_number: int,
        planned_sessions: int | None,
    ) -> "Course":
        return replace(
            self,
            name=name,
            first_session_on=first_session_on,
            first_session_number=first_session_number,
            planned_sessions=planned_sessions,
        )
