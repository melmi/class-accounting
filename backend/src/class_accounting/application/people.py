from dataclasses import dataclass
from uuid import UUID, uuid4

from class_accounting.application.ports import People, Sessions
from class_accounting.domain.errors import DomainError, NotFound
from class_accounting.domain.people import Person, Role, normalize_email


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonInput:
    name: str
    email: str | None
    roles: tuple[Role, ...]


def _clean_email(email: str | None) -> str | None:
    return normalize_email(email or "") or None


def _require_unused_email(people: People, person: Person) -> None:
    if person.email is None:
        return
    owner = people.by_email(person.email)
    if owner is not None and owner.id != person.id:
        raise DomainError("Someone else already has this email.", "email")


def add_person(people: People, data: PersonInput) -> Person:
    person = Person(
        id=uuid4(),
        name=data.name.strip(),
        email=_clean_email(data.email),
        roles=frozenset(data.roles),
    )
    _require_unused_email(people, person)
    people.add(person)
    return person


def edit_person(people: People, sessions: Sessions, person_id: UUID, data: PersonInput) -> Person:
    accountants = people.lock_accountants()
    current = people.get(person_id)
    if current is None:
        raise NotFound("This person no longer exists.")
    edited = current.edited(
        name=data.name.strip(), email=_clean_email(data.email), roles=frozenset(data.roles)
    )
    if Role.ACCOUNTANT not in edited.roles and accountants == {person_id}:
        raise DomainError("The app needs at least one accountant.", "roles")
    _require_unused_email(people, edited)
    people.save(edited)
    if edited.email != current.email:
        sessions.remove_for_person(person_id)
    return edited
