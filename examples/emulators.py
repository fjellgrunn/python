"""Disposable Firestore and GCS exercises. No connection to production endpoints."""

from __future__ import annotations

import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from typing import TYPE_CHECKING
from uuid import uuid4

from google.auth.credentials import AnonymousCredentials
from ledger import HERE, ROUTE, connect, export_rows, import_rows

from fjell import Duplicate, Item, Key, Route, Segment, dumps, loads

if TYPE_CHECKING:
    from fjell.cloud import Firestore, Gcs


def routes() -> dict[str, Route]:
    return {
        "account": Route(ROUTE.segments[:1]),
        "statement": Route(ROUTE.segments[:2]),
        "entry": ROUTE,
        "merchant": Route((Segment("merchants", "merchant"),)),
    }


def readers(backend: str) -> dict[str, Firestore | Gcs]:
    namespace = "run" + uuid4().hex
    credentials = AnonymousCredentials()
    if backend == "firestore":
        from google.cloud import firestore

        from fjell.cloud import Firestore

        if os.getenv("FIRESTORE_EMULATOR_HOST") != "127.0.0.1:8787":
            raise RuntimeError("Start the loopback Firestore emulator at 127.0.0.1:8787")
        client = firestore.Client(project="demo-fjell", credentials=credentials)
        return {
            kt: Firestore(client, route, namespace=namespace) for kt, route in routes().items()
        }
    from google.cloud import storage

    from fjell.cloud import Gcs

    host = "http://127.0.0.1:8788"
    if os.getenv("STORAGE_EMULATOR_HOST") != host:
        raise RuntimeError("Start the loopback object store at " + host)
    buckets = storage.Client(
        project="demo-fjell", credentials=credentials, client_options={"api_endpoint": host}
    )
    bucket = buckets.create_bucket("demo-fjell-" + uuid4().hex)
    return {kt: Gcs(bucket, route, namespace=namespace) for kt, route in routes().items()}


def round_trip(backend: str) -> list[Item]:
    """Use isolated SQL sessions with a real SDK read between them."""
    source = loads((HERE.parent / "fixtures/items.json").read_text())
    with closing(connect()) as db:
        import_rows(db, source)
        rows = export_rows(db)
    stores = readers(backend)
    restored = []
    for row in rows:
        store = stores[row.key.kt]
        store.create(row)
        try:
            store.create(row.with_fields(privateNote="must not overwrite"))
        except Duplicate:
            pass
        else:
            raise AssertionError("duplicate accepted")
        copy = store.get(row.key)
        if copy != row:
            raise AssertionError("changed during storage")
        restored.append(copy)

    # Two clients compete for the same local zero under a different account.
    key = Key("account", "acct-8").child("statement", "2026-11").child("entry", 0)
    other = Item({**rows[2].to_dict(), "key": key.to_dict()})
    entries = stores["entry"]
    if entries.get(key) is not None:
        raise AssertionError("parent leakage")

    def attempt(value: int) -> Item | None:
        candidate = other.with_fields(amountMinor=value)
        try:
            entries.create(candidate)
        except Duplicate:
            return None
        return candidate

    with ThreadPoolExecutor(2) as pool:
        winners = [r for r in pool.map(attempt, [120, 230]) if r is not None]
    if winners != [entries.get(key)] or entries.get(rows[2].key) != rows[2]:
        raise AssertionError("duplicate race or scope failure")
    with closing(connect()) as db:
        import_rows(db, restored)
        result = export_rows(db)
    if result != source:
        raise AssertionError("SQL round trip differs")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("backend", choices=["firestore", "gcs"])
    print(dumps(round_trip(parser.parse_args().backend)))
