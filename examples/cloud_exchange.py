"""Exchange the synthetic ledger with Rust on two loopback emulators."""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path
from uuid import uuid4

from emulators import routes
from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore, storage

from fjell import Conflict, Item, Key, loads
from fjell.cloud import Firestore, Gcs


def exchange(namespace: str, *, confirm: bool) -> None:
    if not re.fullmatch(r"run[0-9a-f]{32}", namespace):
        raise ValueError("expected a disposable exchange namespace")
    host = "http://127.0.0.1:8788"
    if (
        os.getenv("FIRESTORE_EMULATOR_HOST") != "127.0.0.1:8787"
        or os.getenv("STORAGE_EMULATOR_HOST") != host
    ):
        raise RuntimeError("start the loopback emulators first")
    credentials = AnonymousCredentials()
    project = "demo-fjell"
    documents = firestore.Client(project=project, credentials=credentials)
    client = storage.Client(
        project=project, credentials=credentials, client_options={"api_endpoint": host}
    )
    bucket = (
        client.bucket("demo-" + namespace)
        if confirm
        else client.create_bucket("demo-" + namespace)
    )
    rows = loads((Path(__file__).parent.parent / "fixtures/items.json").read_text())
    for row in rows:
        route = routes()[row.key.kt]
        for store in (
            Firestore(documents, route, namespace=namespace),
            Gcs(bucket, route, namespace=namespace),
        ):
            if not confirm:
                store.create(row)
            elif row.key == rows[2].key:
                newer = row.with_fields(category="reviewed")
                other = Key("account", "acct-8").child("statement", "2026-11").child("entry", 0)
                second = Item({**row.to_dict(), "key": other.to_dict()})
                if store.get(row.key) != newer or store.get(other) != second:
                    raise AssertionError("different fields or wrong parent")
                try:
                    store.remove(row)
                except Conflict:
                    pass
                else:
                    raise AssertionError("stale deletion succeeded")
                store.replace(newer, row.with_fields(category="confirmed"))
                store.remove(second)
            elif store.get(row.key) != row:
                raise AssertionError("unexpected change to an unrelated item")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm", help="namespace returned by the first invocation")
    args = parser.parse_args()
    namespace = args.confirm or ("run" + uuid4().hex)
    exchange(namespace, confirm=args.confirm is not None)
    print(namespace)
