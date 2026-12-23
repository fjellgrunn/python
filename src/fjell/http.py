"""Small, framework-neutral GET client and handler for a registered route.

Authentication and error-to-HTTP translation belong to the application. Use a new
reader and policy for each principal. This module makes no network connections.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from .model import Identifier, Invalid, Item, Key, check, kind
from .store import Reader

_log = logging.getLogger(__name__)
_segment = re.compile(r"[a-zA-Z0-9_-]{1,256}")
_integer = re.compile(r"0|-?[1-9][0-9]{0,15}")


@dataclass(frozen=True, slots=True)
class Segment:
    collection: str
    kt: str
    identifier: Literal["str", "int"] = "str"

    def __post_init__(self) -> None:
        kind(self.collection)
        kind(self.kt)
        check(self.identifier in ("str", "int"), "unknown identifier type")

    def parse(self, value: str) -> Identifier:
        check(_segment.fullmatch(value), "unsupported path segment")
        if self.identifier == "str":
            return value
        check(_integer.fullmatch(value), "noncanonical integer")
        return int(value)


@dataclass(frozen=True, slots=True)
class Route:
    """Root-first URL schema. Each position declares one ID representation."""

    segments: tuple[Segment, ...]

    def __post_init__(self) -> None:
        check(1 <= len(self.segments) <= 6, "invalid route depth")

    def path(self, key: Key) -> str:
        pairs = [(x.kt, x.lk) for x in reversed(key.loc)] + [(key.kt, key.pk)]
        check(len(pairs) == len(self.segments), "wrong route depth")
        path = ""
        for segment, (kt, value) in zip(self.segments, pairs, strict=True):
            check(kt == segment.kt and segment.parse(str(value)) == value, "route mismatch")
            path += f"/{segment.collection}/{value}"
        return path

    def parse(self, path: str) -> Key:
        parts = path.split("/")
        check(parts[0] == "" and len(parts) == 2 * len(self.segments) + 1, "wrong path")
        key: Key | None = None
        for i, segment in enumerate(self.segments):
            check(segment.collection == parts[2 * i + 1], "wrong collection")
            value = segment.parse(parts[2 * i + 2])
            key = Key(segment.kt, value) if key is None else key.child(segment.kt, value)
        if key is None:
            raise Invalid("empty route")
        return key


class Registry:
    """Dispatch by the whole type path, not just the leaf type."""

    def __init__(self) -> None:
        self._readers: dict[tuple[str, ...], Reader] = {}

    def register(self, coordinate: tuple[str, ...], reader: Reader) -> None:
        check(
            1 <= len(coordinate) <= 6 and coordinate not in self._readers,
            "duplicate or invalid coordinate",
        )
        for kt in coordinate:
            kind(kt)
        self._readers[coordinate] = reader

    def get(self, key: Key) -> Item | None:
        coordinate = (key.kt, *(x.kt for x in key.loc))
        check(coordinate in self._readers, "unknown coordinate")
        item = self._readers[coordinate].get(key)
        check(item is None or item.key == key, "registry identity mismatch")
        return item


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    body: str = ""

    @property
    def headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json", "Cache-Control": "private, no-store"}


class Endpoint:
    """Project an allowlist of scalar fields. Never forward actor details or expanded refs."""

    def __init__(
        self,
        route: Route,
        reader: Reader,
        can_read: Callable[[Key], bool],
        *,
        fields: tuple[str, ...],
        refs: tuple[str, ...] = (),
    ):
        check(not set(fields).intersection({"key", "events", "refs", "aggs"}), "reserved field")
        for name in (*fields, *refs):
            kind(name)
        self.route, self.reader, self.can_read = route, reader, can_read
        self.fields, self.refs = fields, refs

    def get(self, path: str) -> Response:
        try:
            key = self.route.parse(path)
        except Invalid:
            return Response(400)
        _log.debug("read %s", key.kt)
        if self.can_read(key) is not True:
            return Response(404)
        item = self.reader.get(key)
        if item is None:
            return Response(404)
        check(item.key == key, "unexpected identity")
        raw = item.to_dict()
        if raw["events"]["deleted"]["at"] is not None:
            return Response(404)
        doc = {
            "key": key.to_dict(),
            "events": {
                k: {"at": raw["events"][k]["at"]} for k in ("created", "updated", "deleted")
            },
        }
        for field in self.fields:
            check(
                field in raw and not isinstance(raw[field], list | dict),
                "expected a public scalar",
            )
            doc[field] = raw[field]
        links = {}
        for name in self.refs:
            ref = item.reference(name)
            if ref is not None and self.can_read(ref) is True:
                links[name] = {"key": ref.to_dict()}
        if links:
            doc["refs"] = links
        return Response(200, Item(doc).to_json())


class Client:
    def __init__(self, route: Route, send: Callable[[str], Response]):
        self._route, self._send = route, send

    def get(self, key: Key) -> Item | None:
        response = self._send(self._route.path(key))
        if response.status == 404:
            return None
        if response.status != 200:
            raise OSError(f"GET failed ({response.status})")
        item = Item.from_json(response.body)
        check(item.key == key, "response identity mismatch")
        return item
