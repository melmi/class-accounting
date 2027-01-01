"""The thin layer over psycopg: SQL strings in, immutable dataclasses out."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from psycopg import Connection, Cursor

type Params = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class Query[Row]:
    """A fixed SQL text and the dataclass its rows become.

    Only `%(name)s` parameters may vary. `manage check` prepares every Query declared in
    `queries.py` against the newest schema, so never build SQL text at run time.
    """

    sql: str
    row: type[Row]


@dataclass(frozen=True, slots=True)
class Command:
    """A fixed SQL text that returns no rows."""

    sql: str


def _rows_as[Row](row: type[Row]) -> Callable[[Cursor[Any]], Callable[[Sequence[Any]], Row]]:
    def factory(cursor: Cursor[Any]) -> Callable[[Sequence[Any]], Row]:
        names = [column.name for column in cursor.description or ()]

        def make(values: Sequence[Any]) -> Row:
            # Postgres arrays arrive as lists. Tuples keep the row immutable.
            frozen = (tuple(v) if isinstance(v, list) else v for v in values)
            return row(**dict(zip(names, frozen, strict=True)))

        return make

    return factory


def fetch_all[Row](
    connection: Connection[Any], query: Query[Row], params: Params | None = None
) -> tuple[Row, ...]:
    with connection.cursor(row_factory=_rows_as(query.row)) as cursor:
        return tuple(cursor.execute(query.sql.encode(), params or {}).fetchall())


def fetch_one[Row](
    connection: Connection[Any], query: Query[Row], params: Params | None = None
) -> Row | None:
    with connection.cursor(row_factory=_rows_as(query.row)) as cursor:
        return cursor.execute(query.sql.encode(), params or {}).fetchone()


def execute(connection: Connection[Any], command: Command, params: Params | None = None) -> None:
    connection.execute(command.sql.encode(), params or {})
