"""A deliberately small, lossless subset of Fjell 5's JSON representation."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

type_name = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}")
reserved = frozenset(
    [
        "constructor",
        "prototype",
        "toString",
        "valueOf",
        "hasOwnProperty",
        "isPrototypeOf",
        "propertyIsEnumerable",
        "toLocaleString",
    ]
)
stamp = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z")
MAX_INT = 2**53 - 1
Identifier = str | int
JsonObject = dict[str, Any]


class Invalid(ValueError):
    """A key, record or request violates the wire contract."""


def check(condition: object, message: str) -> None:
    if not condition:
        raise Invalid(message)


def kind(value: str) -> str:
    check(
        isinstance(value, str) and type_name.fullmatch(value) and value not in reserved,
        "invalid key type",
    )
    return value


def _identifier(value: Identifier) -> None:
    check(
        (type(value) is int and abs(value) <= MAX_INT)
        or (
            isinstance(value, str)
            and 0 < len(value) <= 256
            and not re.search(r"[\ud800-\udfff]", value)
        ),
        "expected a nonempty string or safe integer identifier",
    )


def _unique(pairs: list[tuple[str, Any]]) -> JsonObject:
    out: JsonObject = {}
    for k, v in pairs:
        check(k not in out, "duplicate JSON property")
        out[k] = v
    return out


def decode(text: str) -> Any:
    try:
        return json.loads(text, object_pairs_hook=_unique)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise Invalid("malformed JSON") from exc


def _json(value: Any, depth: int = 0) -> None:
    check(depth <= 64, "too deeply nested")
    if isinstance(value, dict):
        for k, v in value.items():
            check(isinstance(k, str), "expected string property name")
            _json(v, depth + 1)
    elif isinstance(value, list):
        for v in value:
            _json(v, depth + 1)
    elif type(value) is int:
        check(abs(value) <= MAX_INT, "integer outside the portable range")
    elif type(value) is float:
        check(math.isfinite(value) and abs(value) <= MAX_INT, "nonportable number")
    else:
        check(value is None or isinstance(value, str | bool), "expected JSON data")


def encode(value: Any) -> str:
    _json(value)
    result = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    check(not re.search(r"[\ud800-\udfff]", result), "unpaired surrogate")
    return result


@dataclass(frozen=True, slots=True)
class Location:
    kt: str
    lk: Identifier

    def __post_init__(self) -> None:
        kind(self.kt)
        _identifier(self.lk)

    def to_dict(self) -> JsonObject:
        return {"kt": self.kt, "lk": self.lk}


@dataclass(frozen=True, slots=True)
class Key:
    kt: str
    pk: Identifier
    loc: tuple[Location, ...] = ()

    def __post_init__(self) -> None:
        kind(self.kt)
        _identifier(self.pk)
        check(
            type(self.loc) is tuple
            and len(self.loc) <= 5
            and all(isinstance(x, Location) for x in self.loc),
            "expected at most five nearest-first locations",
        )

    @classmethod
    def from_dict(cls, obj: JsonObject) -> Key:
        check(
            isinstance(obj, dict) and set(obj) in ({"kt", "pk"}, {"kt", "pk", "loc"}),
            "invalid key properties",
        )
        if "loc" not in obj:
            return cls(obj["kt"], obj["pk"])
        loc = obj["loc"]
        check(isinstance(loc, list) and 1 <= len(loc) <= 5, "invalid locations")
        check(
            all(isinstance(x, dict) and set(x) == {"kt", "lk"} for x in loc),
            "invalid location properties",
        )
        return cls(obj["kt"], obj["pk"], tuple(Location(x["kt"], x["lk"]) for x in loc))

    def to_dict(self) -> JsonObject:
        obj: JsonObject = {"kt": self.kt, "pk": self.pk}
        if self.loc:
            obj["loc"] = [x.to_dict() for x in self.loc]
        return obj

    def token(self) -> str:
        """Stable typed index shared with the TypeScript and Rust previews."""
        return encode([self.kt, self.pk, *[[x.kt, x.lk] for x in self.loc]])

    def child(self, kt: str, pk: Identifier) -> Key:
        return Key(kt, pk, (Location(self.kt, self.pk), *self.loc))

    def parent(self) -> Key | None:
        if not self.loc:
            return None
        first = self.loc[0]
        return Key(first.kt, first.lk, self.loc[1:])


def _reference(value: Any) -> None:
    check(isinstance(value, dict) and "key" in value, "missing reference key")
    Key.from_dict(value["key"])


def _validate(data: JsonObject) -> Key:
    check(isinstance(data, dict) and "key" in data, "item requires a key")
    key = Key.from_dict(data["key"])
    events = data.get("events", {})
    check(
        isinstance(events, dict) and {"created", "updated", "deleted"} <= set(events),
        "managed events required",
    )
    for name, event in events.items():
        check(isinstance(event, dict) and "at" in event, "event requires at")
        at = event["at"]
        if at is not None or name in ("created", "updated"):
            check(
                isinstance(at, str) and stamp.fullmatch(at),
                "expected UTC timestamp with milliseconds",
            )
            try:
                datetime.fromisoformat(at)
                check(at[11:13] != "24", "invalid event timestamp")
            except ValueError as exc:
                raise Invalid("invalid event timestamp") from exc
        if "by" in event:
            Key.from_dict(event["by"])
    refs = data.get("refs", {})
    aggs = data.get("aggs", {})
    check(isinstance(refs, dict) and isinstance(aggs, dict), "invalid relationships")
    for ref in refs.values():
        _reference(ref)
    for group in aggs.values():
        check(isinstance(group, list), "expected aggregation array")
        for ref in group:
            _reference(ref)
    return key


def _equal(left: Any, right: Any) -> bool:
    """Compare validated JSON. Python's bool is a subtype of int."""
    if type(left) in (int, float):
        return type(right) in (int, float) and bool(left == right)
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_equal(v, right[k]) for k, v in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(
            _equal(a, b) for a, b in zip(left, right, strict=True)
        )
    return bool(left == right)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class Item:
    """An immutable JSON snapshot. Every access returns a fresh document."""

    key: Key
    _body: str = field(repr=False)

    def __init__(self, data: Mapping[str, Any]) -> None:
        check(isinstance(data, Mapping), "item must be an object")
        body = encode(dict(data))
        object.__setattr__(self, "key", _validate(decode(body)))
        object.__setattr__(self, "_body", body)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Item):
            return NotImplemented
        return self.key == other.key and (
            self._body == other._body or _equal(self.to_dict(), other.to_dict())
        )

    def __hash__(self) -> int:
        # Equal snapshots can have different serialized numbers.
        return hash(self.key)

    @classmethod
    def from_json(cls, text: str) -> Item:
        return cls(decode(text))

    def to_dict(self) -> JsonObject:
        result: JsonObject = decode(self._body)
        return result

    def to_json(self) -> str:
        return self._body

    def reference(self, name: str) -> Key | None:
        ref = self.to_dict().get("refs", {}).get(name)
        return None if ref is None else Key.from_dict(ref["key"])

    def with_fields(self, **changes: Any) -> Item:
        """Shallowly update explicit fields. The caller owns event timestamps."""
        check("key" not in changes, "cannot change identity")
        return Item({**self.to_dict(), **changes})
