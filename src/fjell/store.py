"""Storage contracts. All mutations have a single, explicit meaning."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from typing import Any, Protocol

from .model import Invalid, Item, Key, check, decode, kind


class Duplicate(Exception):
    """Create found an existing key. Nothing was overwritten."""


class Conflict(Exception):
    """A conditional write found a missing or changed snapshot."""


class Reader(Protocol):
    def get(self, key: Key) -> Item | None: ...


class Store(Reader, Protocol):
    def create(self, item: Item) -> None: ...
    def replace(self, expected: Item, replacement: Item) -> None: ...
    def remove(self, expected: Item) -> None: ...


class Collection(Store, Protocol):
    def children(
        self, kt: str, parent: Key | None, *, limit: int = 50, offset: int = 0
    ) -> list[Item]: ...


def _page(kt: str, limit: int, offset: int) -> None:
    kind(kt)
    check(type(limit) is int and 1 <= limit <= 1000, "invalid limit")
    check(type(offset) is int and 0 <= offset <= 1000000, "invalid offset")


def _same(expected: Item, replacement: Item) -> None:
    check(expected.key == replacement.key, "replacement cannot move an item")


def _owner(key: Key | None) -> str:
    return key.token() if key else ""


class MemoryStore:
    def __init__(self, items: Iterable[Item] = ()):
        self._lock = RLock()
        self._items: dict[Key, Item] = {}
        for item in items:
            self.create(item)

    def get(self, key: Key) -> Item | None:
        with self._lock:
            return self._items.get(key)

    def children(
        self, kt: str, parent: Key | None, *, limit: int = 50, offset: int = 0
    ) -> list[Item]:
        _page(kt, limit, offset)
        with self._lock:
            keys = [k for k in self._items if k.kt == kt and k.parent() == parent]
            return [
                self._items[k] for k in sorted(keys, key=Key.token)[offset : offset + limit]
            ]

    def create(self, item: Item) -> None:
        with self._lock:
            if item.key in self._items:
                raise Duplicate
            self._items[item.key] = item

    def replace(self, expected: Item, replacement: Item) -> None:
        _same(expected, replacement)
        with self._lock:
            if self.get(expected.key) != expected:
                raise Conflict
            self._items[expected.key] = replacement

    def remove(self, expected: Item) -> None:
        with self._lock:
            if self.get(expected.key) != expected:
                raise Conflict
            del self._items[expected.key]


# Identical schema for both language previews. Tokens are compared as bytes, not natural-language text.
class SqlStore:
    """A document table with an indexed parent. The caller owns the connection and transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db: Any = connection
        self._pg = False

    @classmethod
    def postgres(cls, connection: Any) -> SqlStore:
        """Use a psycopg 3 synchronous connection. No driver needed for SQLite."""
        store = cls.__new__(cls)
        store._db = connection
        store._pg = True
        return store

    def _exec(self, sql: str, args: tuple[Any, ...] = ()) -> Any:
        return self._db.execute(sql.replace("?", "%s") if self._pg else sql, args)

    def initialize(self) -> None:
        """Explicit opt-in DDL. Run against a new schema, never a production migration."""
        collation = 'COLLATE "C"' if self._pg else "COLLATE BINARY"
        self._exec(f"""CREATE TABLE IF NOT EXISTS fjell_items (
            token TEXT {collation} PRIMARY KEY NOT NULL,
            kt TEXT {collation} NOT NULL, owner TEXT {collation} NOT NULL,
            body TEXT {collation} NOT NULL)""")
        self._exec("CREATE INDEX IF NOT EXISTS fjell_parent ON fjell_items (kt, owner, token)")

    @staticmethod
    def _item(row: tuple[str, str, str, str]) -> Item:
        token, kt, owner, body = row
        item = Item.from_json(body)
        if token != item.key.token() or kt != item.key.kt or owner != _owner(item.key.parent()):
            raise Invalid("inconsistent stored identity")
        return item

    def get(self, key: Key) -> Item | None:
        row = self._exec(
            "SELECT token, kt, owner, body FROM fjell_items WHERE token = ?", (key.token(),)
        ).fetchone()
        return self._item(row) if row else None

    def children(
        self, kt: str, parent: Key | None, *, limit: int = 50, offset: int = 0
    ) -> list[Item]:
        _page(kt, limit, offset)
        rows = self._exec(
            """SELECT token, kt, owner, body FROM fjell_items
            WHERE kt = ? AND owner = ? ORDER BY token LIMIT ? OFFSET ?""",
            (kt, _owner(parent), limit, offset),
        )
        return [self._item(row) for row in rows]

    def create(self, item: Item) -> None:
        key = item.key
        inserted = self._exec(
            """INSERT INTO fjell_items (token, kt, owner, body)
          VALUES (?, ?, ?, ?) ON CONFLICT (token) DO NOTHING""",
            (key.token(), key.kt, _owner(key.parent()), item.to_json()),
        )
        if inserted.rowcount != 1:
            raise Duplicate

    def _match(self, expected: Item) -> tuple[str, str, str, str]:
        # Writers can serialize the same JSON with different whitespace or
        # exponent notation. Compare parsed content, then guard the mutation
        # with the exact bytes just read to close the read/write race.
        key = expected.key
        row = self._exec(
            "SELECT token, kt, owner, body FROM fjell_items WHERE token = ?", (key.token(),)
        ).fetchone()
        if not row or self._item(row) != expected:
            raise Conflict
        return (key.token(), key.kt, _owner(key.parent()), row[3])

    def replace(self, expected: Item, replacement: Item) -> None:
        _same(expected, replacement)
        updated = self._exec(
            """UPDATE fjell_items SET body = ?
          WHERE token = ? AND kt = ? AND owner = ? AND body = ?""",
            (replacement.to_json(), *self._match(expected)),
        )
        if updated.rowcount != 1:
            raise Conflict

    def remove(self, expected: Item) -> None:
        removed = self._exec(
            """DELETE FROM fjell_items
          WHERE token = ? AND kt = ? AND owner = ? AND body = ?""",
            self._match(expected),
        )
        if removed.rowcount != 1:
            raise Conflict


def loads(text: str) -> list[Item]:
    data = decode(text)
    check(isinstance(data, list), "expected a JSON array")
    items = [Item(row) for row in data]
    check(len({i.key for i in items}) == len(items), "duplicate key in snapshot")
    return items


def dumps(items: Iterable[Item]) -> str:
    batch = list(items)
    check(len({i.key for i in batch}) == len(batch), "duplicate key in snapshot")
    return "[" + ",".join(item.to_json() for item in batch) + "]"


def save_snapshot(path: Path, items: Iterable[Item]) -> None:
    """Publish a complete, create-only snapshot to a trusted local directory."""
    _publish(path, dumps(items), replace=False)


def _publish(path: Path, data: str, *, replace: bool) -> None:
    with NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        try:
            fp.write(data.encode("utf-8"))
            fp.flush()
            os.fsync(fp.fileno())
            if replace:
                os.replace(fp.name, path)
            else:
                try:
                    os.link(fp.name, path)
                except FileExistsError as exc:
                    raise Duplicate from exc
        finally:
            Path(fp.name).unlink(missing_ok=True)


def copy_verified(source: Reader, destination: Store, key: Key) -> bool:
    """Copy one full record. True for a new copy, False for a verified retry.

    Never change the source. Use uncached, authoritative readers and a stable
    source snapshot. This function does not provide a cross-store transaction.
    """
    original = source.get(key)
    if original is None or original.key != key:
        raise Conflict
    try:
        destination.create(original)
        created = True
    except Duplicate:
        created = False
    if destination.get(key) != original or source.get(key) != original:
        raise Conflict
    return created
