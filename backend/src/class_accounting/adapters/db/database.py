from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg import Connection
from psycopg.errors import UniqueViolation

from class_accounting.adapters.db.repositories import (
    PostgresCourses,
    PostgresPeople,
    PostgresSessions,
)
from class_accounting.domain.errors import DomainError


@dataclass(frozen=True, slots=True, kw_only=True)
class Store:
    """The repositories of one transaction."""

    people: PostgresPeople
    courses: PostgresCourses
    sessions: PostgresSessions


class Database:
    """Keeps one connection and reuses it for every request of this Lambda instance.

    An instance handles one request at a time, so one connection is enough. Neon's pooler
    shares server connections between instances.
    """

    def __init__(self, url: str) -> None:
        self._url = url
        self._connection: Connection[Any] | None = None

    def _connected(self) -> Connection[Any]:
        connection = self._connection
        if connection is not None and not connection.closed:
            try:
                connection.execute("select 1")
                return connection
            except psycopg.OperationalError:
                connection.close()
        # Prepared statements do not mix well with a pooler, so they stay off.
        self._connection = psycopg.connect(
            self._url, autocommit=True, prepare_threshold=None, connect_timeout=10
        )
        return self._connection

    @contextmanager
    def transaction(self) -> Iterator[Store]:
        """Everything inside is saved together, or not at all when something fails."""
        connection = self._connected()
        try:
            with connection.transaction():
                yield Store(
                    people=PostgresPeople(connection),
                    courses=PostgresCourses(connection),
                    sessions=PostgresSessions(connection),
                )
        except UniqueViolation as error:
            # Two people saved the same thing at the same moment.
            raise DomainError("Someone just saved the same details. Please try again.") from error

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
