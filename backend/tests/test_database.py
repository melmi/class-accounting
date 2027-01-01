import re
from dataclasses import dataclass
from pathlib import Path

import psycopg
import pytest

import class_accounting
from class_accounting.adapters.db.migrations import (
    MIGRATIONS,
    CheckFailed,
    apply_migrations,
    check_everything,
    check_queries,
    temporary_database,
)
from class_accounting.adapters.db.query import Command, Query
from class_accounting.domain.people import Role


@dataclass(frozen=True)
class NameRow:
    name: str


@dataclass(frozen=True)
class NumberRow:
    name: int


def test_migrations_and_all_queries_are_valid(server_url):
    assert "ALL_PEOPLE" in check_everything(server_url)


@pytest.mark.parametrize(
    ("statement", "problem"),
    [
        (Query("select missing from course", NameRow), 'column "missing" does not exist'),
        (Query("select id from course", NameRow), "returns ['id']"),
        (Query("select name from course", NumberRow), "name is text"),
        (Command("update course set missing = %(x)s"), 'column "missing"'),
        (Command("select name from course"), "must be a Query"),
    ],
)
def test_a_query_that_does_not_fit_the_schema_is_reported(database_url, statement, problem):
    with pytest.raises(CheckFailed, match=re.escape(problem)) as error:
        check_queries(database_url, {"BROKEN": statement})
    assert str(error.value).startswith("BROKEN: ")


@pytest.mark.parametrize(
    ("migration", "problem"),
    [
        ("drop table person;", "ban-drop-table"),
        ("alter table nothing add column x text;", 'relation "nothing" does not exist'),
        (
            "-- squawk-ignore renaming-column\nalter table course rename column name to title;",
            'column "name" does not exist',
        ),
        ("create table bad (id uuid;", "syntax"),
    ],
)
def test_a_bad_migration_is_stopped_before_it_runs(server_url, tmp_path, migration, problem):
    for file in MIGRATIONS.glob("*.sql"):
        (tmp_path / file.name).write_text(file.read_text("utf-8"), "utf-8")
    timeouts = "set local lock_timeout = '2s';\nset local statement_timeout = '30s';\n"
    down = "alter table course rename column title to name;" if "rename" in migration else ""
    (tmp_path / "20990101000000_bad.sql").write_text(
        f"-- migrate:up\n{timeouts}{migration}\n-- migrate:down\n{down}\n", "utf-8"
    )
    with pytest.raises(CheckFailed, match=f"(?i){problem}"):
        check_everything(server_url, tmp_path)


def test_sql_is_declared_only_in_queries():
    """SQL anywhere else would escape the query check."""
    source = Path(class_accounting.__file__).parent
    allowed = {"queries.py", "migrations.py"}
    for file in source.rglob("*.py"):
        if file.name not in allowed:
            text = file.read_text("utf-8")
            assert not re.search(r"\b(Query|Command)\(", text), file
            if file.name not in {"query.py", "database.py"}:
                assert ".execute(" not in text, file


def test_reconnects_after_the_connection_drops(database, database_url):
    with database.transaction() as store:
        store.people.all()
    with psycopg.connect(database_url, autocommit=True) as other:
        other.execute(
            "select pg_terminate_backend(pid) from pg_stat_activity "
            "where datname = current_database() and pid <> pg_backend_pid()"
        )
    with database.transaction() as store:
        assert store.people.all() == ()


def test_a_failed_transaction_saves_nothing(database, register):
    register("Ada", "ada@example.com", Role.ACCOUNTANT)
    with pytest.raises(RuntimeError), database.transaction() as store:
        (ada,) = store.people.all()
        store.people.save(ada.edited(name="Changed", email=ada.email, roles=ada.roles))
        raise RuntimeError
    with database.transaction() as store:
        assert [person.name for person in store.people.all()] == ["Ada"]


def test_apply_migrations_twice_changes_nothing(server_url):
    with temporary_database(server_url) as url:
        apply_migrations(url)
        apply_migrations(url)
