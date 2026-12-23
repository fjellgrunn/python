"""Run the same CRUD checks at multiple storage boundaries, without deleting the source."""

from __future__ import annotations

import argparse
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from ledger import ENTRY, HERE, connect

from fjell import (
    CachedStore,
    Conflict,
    Duplicate,
    FileStore,
    Item,
    MemoryStore,
    SqlStore,
    Store,
    copy_verified,
    loads,
)


def exercise(store: Store, original: Item) -> None:
    """Exercise a disposable key. Only the synthetic copy is removed."""
    key = original.key
    edited = original.with_fields(category="reference")
    if store.get(key) is not None:
        raise RuntimeError("refuse to touch preexisting data")
    store.create(original)
    try:
        store.create(edited)
    except Duplicate:
        pass
    else:
        raise AssertionError("overwrote an existing key")
    if store.get(key) != original:
        raise AssertionError("lost the first value")
    store.replace(original, edited)
    for op in (lambda: store.replace(original, original), lambda: store.remove(original)):
        try:
            op()
        except Conflict:
            pass
        else:
            raise AssertionError("stale mutation succeeded")
    if store.get(key) != edited:
        raise AssertionError("lost the edit")
    store.remove(edited)
    if store.get(key) is not None:
        raise AssertionError("remove failed")


def journey(emulators: bool = False) -> None:
    import sqlite3

    original = MemoryStore(loads((HERE.parent / "fixtures/items.json").read_text()))
    entry = original.get(ENTRY)
    if entry is None:
        raise RuntimeError("fixture missing")
    with TemporaryDirectory() as folder, closing(connect()) as db:
        # Keep even the SQL table isolated in a temporary schema.
        if isinstance(db, sqlite3.Connection):
            sql = SqlStore(db)
        else:
            db.execute("CREATE TEMP TABLE fjell_session_marker (id int)")
            db.execute("SET LOCAL search_path = pg_temp")
            sql = SqlStore.postgres(db)
        sql.initialize()
        steps: list[tuple[str, Store]] = [("SQL", sql), ("file", FileStore(Path(folder)))]
        if emulators:
            from emulators import readers

            steps.extend(
                (backend, readers(backend)["entry"]) for backend in ("gcs", "firestore")
            )
        cache = CachedStore(MemoryStore())
        steps.append(("cached replica", cache))
        previous: Store = original
        for name, store in steps:
            exercise(store, entry)
            if not copy_verified(previous, store, ENTRY):
                raise AssertionError("first transfer did not create a record")
            if copy_verified(previous, store, ENTRY):
                raise AssertionError("retry was not idempotent")
            print(f"{name} • CRUD and verified retry passed")
            previous = store
        cache.invalidate(ENTRY)
        if cache.get(ENTRY) != entry or original.get(ENTRY) != entry:
            raise AssertionError("eviction destroyed a record")
        print("Evicted and refetched entry 0. Source preserved.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--emulators", action="store_true")
    journey(parser.parse_args().emulators)
