"""Commands for the person running the app: check, migrate, add-accountant and types."""

import argparse
import os
import sys
from pathlib import Path

from class_accounting.adapters.db.database import Database
from class_accounting.adapters.db.migrations import (
    CheckFailed,
    apply_migrations,
    check_everything,
)
from class_accounting.application.courses import CourseInput
from class_accounting.application.people import PersonInput, add_person
from class_accounting.domain.errors import DomainError, SignInProblem
from class_accounting.domain.people import Role
from class_accounting.entrypoints.json_data import typescript
from class_accounting.entrypoints.local_api import LOCAL_DATABASE_URL
from class_accounting.entrypoints.views import CourseView, ErrorView, PersonView

_TYPES_FILE = Path(__file__).resolve().parents[4] / "frontend" / "src" / "api" / "types.ts"


def typescript_types() -> str:
    return typescript(
        Role, SignInProblem, PersonInput, CourseInput, PersonView, CourseView, ErrorView
    )


def _add_accountant(url: str, name: str, email: str, *, also_student: bool) -> None:
    roles = (Role.ACCOUNTANT, Role.STUDENT) if also_student else (Role.ACCOUNTANT,)
    database = Database(url)
    with database.transaction() as store:
        person = add_person(store.people, PersonInput(name=name, email=email, roles=roles))
    database.close()
    print(f"{person.name} can now sign in with {person.email}.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="manage", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="test the migrations and every query, changing nothing")
    commands.add_parser("migrate", help="run the same checks, then update the database")
    commands.add_parser("types", help="write the TypeScript types for the React app")
    accountant = commands.add_parser("add-accountant", help="register someone who can sign in")
    accountant.add_argument("name")
    accountant.add_argument("email")
    accountant.add_argument("--also-student", action="store_true")
    arguments = parser.parse_args()
    url = os.environ.get("DATABASE_URL", LOCAL_DATABASE_URL)

    try:
        match arguments.command:
            case "check":
                print(f"Migrations and {len(check_everything(url))} queries are fine.")
            case "migrate":
                checked = check_everything(url)
                apply_migrations(url)
                print(f"Database updated. {len(checked)} queries match the schema.")
            case "types":
                _TYPES_FILE.write_text(typescript_types(), "utf-8", newline="\n")
                print(f"Wrote {_TYPES_FILE}")
            case "add-accountant":
                _add_accountant(
                    url, arguments.name, arguments.email, also_student=arguments.also_student
                )
    except (CheckFailed, DomainError) as error:
        sys.exit(str(error))
