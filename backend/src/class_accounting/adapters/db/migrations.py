"""Validates migrations and queries on a temporary database before anything real changes."""

import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import fields
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, get_type_hints
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

import psycopg
from psycopg import Connection, sql

from class_accounting.adapters.db import queries
from class_accounting.adapters.db.query import Command, Query

_REPOSITORY = Path(__file__).resolve().parents[5]
MIGRATIONS = _REPOSITORY / "backend" / "migrations"

_PARAMETER = re.compile(r"%\((\w+)\)s")
_POSTGRES_TYPES: dict[object, frozenset[str]] = {
    UUID: frozenset({"uuid"}),
    str: frozenset({"text", "varchar"}),
    int: frozenset({"int2", "int4", "int8"}),
    bool: frozenset({"bool"}),
    Decimal: frozenset({"numeric"}),
    date: frozenset({"date"}),
    datetime: frozenset({"timestamptz"}),
    bytes: frozenset({"bytea"}),
    tuple[str, ...]: frozenset({"text[]"}),
}


class CheckFailed(Exception):
    pass


def _run(arguments: list[str], **environment: str) -> None:
    result = subprocess.run(
        arguments, env={**os.environ, **environment}, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise CheckFailed(f"{result.stdout}{result.stderr}".strip())


def _dbmate(url: str, command: str, migrations: Path) -> None:
    program = shutil.which("dbmate", path=_REPOSITORY / "node_modules" / ".bin")
    if program is None:
        raise CheckFailed("dbmate is missing. Run `npm install` in the project folder.")
    _run(
        [program, "--migrations-dir", str(migrations), "--no-dump-schema", command],
        # The Python driver and dbmate name the same protocol differently.
        DATABASE_URL=url.replace("postgresql://", "postgres://", 1),
    )


def apply_migrations(url: str, migrations: Path = MIGRATIONS) -> None:
    _dbmate(url, "migrate", migrations)


@contextmanager
def temporary_database(url: str) -> Iterator[str]:
    """An empty database on the same server, removed afterwards."""
    name = f"check_{uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as server:
        server.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
        try:
            yield urlunsplit(urlsplit(url)._replace(path=f"/{name}"))
        finally:
            server.execute(
                sql.SQL("drop database if exists {} with (force)").format(sql.Identifier(name))
            )


def lint_migrations(migrations: Path = MIGRATIONS) -> None:
    """Squawk looks for statements that fail or block on a database in use."""
    program = shutil.which("squawk")
    if program is None:
        raise CheckFailed("squawk is missing. Run the command through `uv run`.")
    with tempfile.TemporaryDirectory() as folder:
        # Undoing a migration drops things on purpose, so only the "up" part is checked.
        for migration in sorted(migrations.glob("*.sql")):
            up = migration.read_text("utf-8").split("-- migrate:down")[0]
            (Path(folder) / migration.name).write_text(up, "utf-8")
        config = str(_REPOSITORY / "backend" / ".squawk.toml")
        _run([program, "--config", config, *map(str, sorted(Path(folder).glob("*.sql")))])


def _result_columns(connection: Connection[Any], statement: str) -> dict[str, str]:
    """Ask Postgres to prepare the statement, without running it."""
    numbers: dict[str, int] = {}

    def numbered(match: re.Match[str]) -> str:
        return f"${numbers.setdefault(match[1], len(numbers) + 1)}"

    prepared = connection.pgconn.prepare(b"", _PARAMETER.sub(numbered, statement).encode())
    if prepared.error_message:
        raise CheckFailed(prepared.error_message.decode().strip())
    description = connection.pgconn.describe_prepared(b"")

    def type_name(oid: int) -> str:
        info = connection.adapters.types.get(oid)
        if info is None:
            return f"type {oid}"
        return f"{info.name}[]" if oid == info.array_oid else info.name

    return {
        (description.fname(i) or b"").decode(): type_name(description.ftype(i))
        for i in range(description.nfields)
    }


def _check_query(connection: Connection[Any], query: Query[Any] | Command) -> None:
    columns = _result_columns(connection, query.sql)
    if isinstance(query, Command):
        if columns:
            raise CheckFailed("returns rows, so it must be a Query")
        return
    hints = get_type_hints(query.row)
    expected = {field.name for field in fields(query.row)}
    if columns.keys() != expected:
        raise CheckFailed(
            f"returns {sorted(columns)}, but {query.row.__name__} has {sorted(expected)}"
        )
    for name, postgres_type in columns.items():
        hint = hints[name]
        args = getattr(hint, "__args__", ())
        if type(None) in args:
            (hint,) = (arg for arg in args if arg is not type(None))
        if postgres_type not in _POSTGRES_TYPES[hint]:
            raise CheckFailed(f"{name} is {postgres_type}, which does not fit {hint}")


def check_queries(
    url: str, statements: dict[str, Query[Any] | Command] | None = None
) -> tuple[str, ...]:
    """Prepare every statement in `queries.py` against the schema at `url`."""
    if statements is None:
        statements = {
            name: value
            for name, value in vars(queries).items()
            if isinstance(value, Query | Command)
        }
    problems = []
    with psycopg.connect(url, autocommit=True) as connection:
        for name, statement in statements.items():
            try:
                _check_query(connection, statement)
            except CheckFailed as error:
                problems.append(f"{name}: {error}")
    if problems:
        raise CheckFailed("\n".join(problems))
    return tuple(statements)


def check_everything(url: str, migrations: Path = MIGRATIONS) -> tuple[str, ...]:
    """Lint the migrations, run them on a temporary database and test every query there."""
    lint_migrations(migrations)
    with temporary_database(url) as temporary:
        apply_migrations(temporary, migrations)
        # The newest migration must also be undoable.
        _dbmate(temporary, "rollback", migrations)
        apply_migrations(temporary, migrations)
        return check_queries(temporary)
