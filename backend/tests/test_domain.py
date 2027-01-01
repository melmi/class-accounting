from dataclasses import FrozenInstanceError, fields, is_dataclass
from datetime import date
from importlib import import_module
from importlib.util import find_spec
from pkgutil import walk_packages
from uuid import uuid4

import pytest

import class_accounting
from class_accounting.domain.courses import Course
from class_accounting.domain.errors import DomainError
from class_accounting.domain.people import Person, Role


def person(**changes) -> Person:
    values = {
        "id": uuid4(),
        "name": "Ada",
        "email": "ada@example.com",
        "roles": frozenset({Role.STUDENT}),
        "google_subject": "g-1",
    }
    return Person(**values | changes)


def course(**changes) -> Course:
    values = {
        "id": uuid4(),
        "name": "World History",
        "first_session_on": date(2027, 1, 2),
        "first_session_number": 1,
        "planned_sessions": None,
    }
    return Course(**values | changes)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"name": ""}, "name"),
        ({"name": " Ada"}, "name"),
        ({"roles": frozenset()}, "roles"),
        ({"email": "not an email"}, "email"),
        ({"email": "Ada@Example.com"}, "email"),
        ({"email": None, "roles": frozenset({Role.ACCOUNTANT})}, "email"),
    ],
)
def test_invalid_person(changes, field):
    with pytest.raises(DomainError) as error:
        person(**changes)
    assert error.value.field == field


def test_a_student_does_not_need_an_email():
    assert person(email=None, google_subject=None).email is None


def test_changing_the_email_unlinks_the_google_account():
    ada = person()
    roles = ada.roles
    assert ada.edited(name="Ada L", email=ada.email, roles=roles).google_subject == "g-1"
    assert ada.edited(name="Ada", email="new@example.com", roles=roles).google_subject is None


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"name": ""}, "name"),
        ({"first_session_number": 0}, "first_session_number"),
        ({"planned_sessions": 0}, "planned_sessions"),
    ],
)
def test_invalid_course(changes, field):
    with pytest.raises(DomainError) as error:
        course(**changes)
    assert error.value.field == field


def test_a_class_meets_on_the_weekday_of_its_first_session():
    assert course(first_session_on=date(2027, 1, 2)).weekday == "Saturday"


def test_every_dataclass_is_immutable_and_pydantic_is_not_used():
    found = set()
    for module in walk_packages(class_accounting.__path__, "class_accounting."):
        if module.name.endswith("lambda_api"):
            continue  # Needs production settings to load.
        for value in vars(import_module(module.name)).values():
            if isinstance(value, type) and is_dataclass(value):
                found.add(value)
                assert value.__dataclass_params__.frozen, f"{value} can be changed"
                assert not any("list[" in str(f.type) for f in fields(value)), value
    assert Person in found
    with pytest.raises(FrozenInstanceError):
        person().name = "Grace"
    assert find_spec("pydantic") is None
