"""Turns JSON into the app's dataclasses and back, using only their type hints."""

import json
from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from datetime import date
from enum import StrEnum
from types import UnionType
from typing import Any, get_args, get_origin, get_type_hints
from uuid import UUID

from class_accounting.domain.errors import DomainError

_MAX_INT = 2**31 - 1  # Postgres integer


def _parse_str(value: object, field: str) -> str:
    if not isinstance(value, str) or "\x00" in value:
        raise DomainError("Enter text.", field)
    if len(value) > 200:
        raise DomainError("Use at most 200 characters.", field)
    return value


def _parse_int(value: object, field: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or abs(value) > _MAX_INT:
        raise DomainError("Enter a whole number.", field)
    return value


def _parse_date(value: object, field: str) -> date:
    try:
        return date.fromisoformat(_parse_str(value, field))
    except ValueError:
        raise DomainError("Enter a date.", field) from None


_PARSERS: dict[object, Callable[[object, str], object]] = {
    str: _parse_str,
    int: _parse_int,
    date: _parse_date,
}


def _parse_value(hint: Any, value: object, field: str) -> object:
    if isinstance(hint, UnionType):
        (inner,) = (arg for arg in get_args(hint) if arg is not type(None))
        return None if value is None else _parse_value(inner, value, field)
    if get_origin(hint) is tuple:
        if not isinstance(value, list):
            raise DomainError("Enter a list.", field)
        return tuple(_parse_value(get_args(hint)[0], item, field) for item in value)
    if isinstance(hint, type) and issubclass(hint, StrEnum):
        try:
            return hint(_parse_str(value, field))
        except ValueError:
            raise DomainError("Choose one of the options.", field) from None
    return _PARSERS[hint](value, field)


def parse[Input](cls: type[Input], body: str | None) -> Input:
    """Read a flat input dataclass from a JSON request body. Every field is required."""
    try:
        data = json.loads(body or "")
    except ValueError:
        raise DomainError("The request is not valid JSON.") from None
    if not isinstance(data, dict):
        raise DomainError("The request must be a JSON object.")
    hints = get_type_hints(cls)
    missing = hints.keys() - data.keys()
    if missing:
        raise DomainError("This field is required.", min(missing))
    return cls(**{name: _parse_value(hint, data[name], name) for name, hint in hints.items()})


def _encode(value: object) -> object:
    if isinstance(value, date | UUID):
        return str(value)
    raise TypeError(f"Cannot turn {type(value).__name__} into JSON")


def to_json(value: object) -> str:
    """Write a dataclass, or a tuple of them, as JSON."""
    if isinstance(value, tuple):
        return json.dumps([asdict(item) for item in value], default=_encode)
    if not is_dataclass(value) or isinstance(value, type):
        raise TypeError(f"Cannot turn {type(value).__name__} into JSON")
    return json.dumps(asdict(value), default=_encode)


def _typescript_type(hint: Any) -> str:
    if isinstance(hint, UnionType):
        return " | ".join(_typescript_type(arg) for arg in get_args(hint))
    if get_origin(hint) is tuple:
        return f"readonly {_typescript_type(get_args(hint)[0])}[]"
    if isinstance(hint, type) and issubclass(hint, StrEnum):
        return hint.__name__
    return {str: "string", UUID: "string", date: "string", int: "number", type(None): "null"}[hint]


def typescript(*types: type) -> str:
    """TypeScript versions of the given enums and dataclasses."""
    blocks = ["// Generated from the Python dataclasses by `npm run types`. Do not edit."]
    for cls in types:
        if issubclass(cls, StrEnum):
            blocks.append(
                f"export type {cls.__name__} = " + " | ".join(f"'{item.value}'" for item in cls)
            )
        else:
            hints = get_type_hints(cls)
            lines = [f"  readonly {name}: {_typescript_type(hint)}" for name, hint in hints.items()]
            blocks.append("\n".join([f"export interface {cls.__name__} {{", *lines, "}"]))
    return "\n\n".join(blocks) + "\n"
