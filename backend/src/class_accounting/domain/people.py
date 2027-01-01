import re
from dataclasses import dataclass, replace
from enum import StrEnum
from uuid import UUID

from class_accounting.domain.errors import DomainError, NotAllowed, SignInProblem

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class Role(StrEnum):
    ACCOUNTANT = "accountant"
    TEACHER = "teacher"
    STUDENT = "student"


def normalize_email(email: str) -> str:
    return email.strip().lower()


@dataclass(frozen=True, slots=True, kw_only=True)
class Person:
    """Someone the accountant has registered. One person can hold several roles."""

    id: UUID
    name: str
    email: str | None
    roles: frozenset[Role]
    google_subject: str | None = None

    def __post_init__(self) -> None:
        if not self.name or self.name != self.name.strip():
            raise DomainError("Enter a name.", "name")
        if not self.roles:
            raise DomainError("Choose at least one role.", "roles")
        if self.email is not None and (
            self.email != normalize_email(self.email) or not _EMAIL.fullmatch(self.email)
        ):
            raise DomainError("Enter a valid email address.", "email")
        if Role.ACCOUNTANT in self.roles and self.email is None:
            raise DomainError("An accountant needs an email to sign in.", "email")

    def edited(self, *, name: str, email: str | None, roles: frozenset[Role]) -> "Person":
        # A new email means a different Google account, which links at its first sign-in.
        google_subject = self.google_subject if email == self.email else None
        return replace(self, name=name, email=email, roles=roles, google_subject=google_subject)

    def linked_to_google(self, subject: str) -> "Person":
        if self.google_subject not in (None, subject):
            raise NotAllowed(
                "This email now belongs to a different Google account.",
                SignInProblem.DIFFERENT_ACCOUNT,
            )
        return replace(self, google_subject=subject)
