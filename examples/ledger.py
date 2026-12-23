"""Round-trip a small ledger between relational rows and nested JSON.

Run with Python 3.11+. The default is in-memory SQLite. For a disposable PostgreSQL
database, set FJELL_TEST_DSN and install the postgres extra. Only TEMP tables are used.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

from fjell import (
    Cache,
    Client,
    Endpoint,
    Invalid,
    Item,
    Key,
    MemoryStore,
    Route,
    Segment,
    dumps,
    loads,
)

HERE = Path(__file__).resolve().parent
ACCOUNT = Key("account", "acct-7")
STATEMENT = ACCOUNT.child("statement", "2026-11")
ENTRY = STATEMENT.child("entry", 0)
ROUTE = Route(
    (
        Segment("accounts", "account"),
        Segment("statements", "statement"),
        Segment("entries", "entry", "int"),
    )
)

# The event envelope travels independently of searchable business columns.
DDL = [
    """CREATE TEMP TABLE ledger_accounts (
 account_id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL, events TEXT NOT NULL)""",
    """CREATE TEMP TABLE ledger_merchants (
 merchant_id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, events TEXT NOT NULL)""",
    """CREATE TEMP TABLE ledger_statements (
 account_id TEXT NOT NULL REFERENCES ledger_accounts(account_id),
 period TEXT NOT NULL, status TEXT NOT NULL, events TEXT NOT NULL,
 PRIMARY KEY (account_id, period))""",
    """CREATE TEMP TABLE ledger_entries (
 account_id TEXT NOT NULL, period TEXT NOT NULL, entry_no BIGINT NOT NULL,
 amount_minor BIGINT NOT NULL, currency TEXT NOT NULL, category TEXT NOT NULL,
 merchant_id TEXT NOT NULL REFERENCES ledger_merchants(merchant_id),
 events TEXT NOT NULL,
 PRIMARY KEY (account_id, period, entry_no),
 FOREIGN KEY (account_id, period) REFERENCES ledger_statements(account_id, period))""",
]


def connect() -> Any:
    dsn = os.getenv("FJELL_TEST_DSN")
    if dsn:
        import psycopg

        return psycopg.connect(dsn)
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    return db


def check(ok: bool) -> None:
    if not ok:
        raise Invalid("ledger shape or ownership mismatch")


def import_rows(db: Any, items: list[Item]) -> None:
    """Small, strict importer. Caller controls commit. Refuse unmodeled fields."""
    for sql in DDL:
        db.execute(sql)
    marker = "?" if isinstance(db, sqlite3.Connection) else "%s"

    def insert(sql: str, values: tuple[Any, ...]) -> None:
        db.execute(sql.replace("?", marker), values)

    # Insert referenced and primary rows first. Never interpolate data into SQL.
    fields = {
        "account": {"label"},
        "merchant": {"name"},
        "statement": {"status"},
        "entry": {"amountMinor", "currency", "category", "refs"},
    }
    check(all(item.key.kt in fields for item in items))
    for kt, columns in fields.items():
        for item in items:
            k = item.key
            if k.kt != kt:
                continue
            doc = item.to_dict()
            check(set(doc) == columns | {"key", "events"})
            check(all(isinstance(doc[c], str) for c in columns - {"amountMinor", "refs"}))
            events = json.dumps(doc["events"])
            if kt == "account":
                check(not k.loc and isinstance(k.pk, str))
                insert(
                    "INSERT INTO ledger_accounts VALUES (?,?,?)", (k.pk, doc["label"], events)
                )
            elif kt == "merchant":
                check(not k.loc and isinstance(k.pk, str))
                insert(
                    "INSERT INTO ledger_merchants VALUES (?,?,?)", (k.pk, doc["name"], events)
                )
            elif kt == "statement":
                check(
                    len(k.loc) == 1
                    and k.loc[0].kt == "account"
                    and isinstance(k.loc[0].lk, str)
                    and isinstance(k.pk, str)
                )
                insert(
                    "INSERT INTO ledger_statements VALUES (?,?,?,?)",
                    (k.loc[0].lk, k.pk, doc["status"], events),
                )
            else:
                ROUTE.path(k)
                merchant = item.reference("merchant")
                if merchant is None or merchant.kt != "merchant" or merchant.loc:
                    raise Invalid("expected independent merchant")
                check(isinstance(merchant.pk, str) and type(doc["amountMinor"]) is int)
                check(doc["refs"] == {"merchant": {"key": merchant.to_dict()}})
                insert(
                    "INSERT INTO ledger_entries VALUES (?,?,?,?,?,?,?,?)",
                    (
                        k.loc[1].lk,
                        k.loc[0].lk,
                        k.pk,
                        doc["amountMinor"],
                        doc["currency"],
                        doc["category"],
                        merchant.pk,
                        events,
                    ),
                )


def export_rows(db: Any) -> list[Item]:
    """Four ordered queries for the entire small fixture. No per-entry lookups."""
    rows = []
    for aid, label, events in db.execute(
        "SELECT account_id,label,events FROM ledger_accounts ORDER BY account_id"
    ):
        rows.append(
            Item(
                dict(key=Key("account", aid).to_dict(), label=label, events=json.loads(events))
            )
        )
    for aid, period, status, events in db.execute(
        "SELECT account_id,period,status,events FROM ledger_statements ORDER BY account_id,period"
    ):
        key = Key("account", aid).child("statement", period)
        rows.append(Item(dict(key=key.to_dict(), status=status, events=json.loads(events))))
    for aid, period, seq, amount, currency, category, mid, events in db.execute(
        """SELECT account_id,period,entry_no,amount_minor,currency,category,merchant_id,events
           FROM ledger_entries ORDER BY account_id,period,entry_no"""
    ):
        key = Key("account", aid).child("statement", period).child("entry", seq)
        rows.append(
            Item(
                dict(
                    key=key.to_dict(),
                    amountMinor=amount,
                    currency=currency,
                    category=category,
                    refs={"merchant": {"key": Key("merchant", mid).to_dict()}},
                    events=json.loads(events),
                )
            )
        )
    for mid, name, events in db.execute(
        "SELECT merchant_id,name,events FROM ledger_merchants ORDER BY merchant_id"
    ):
        rows.append(
            Item(dict(key=Key("merchant", mid).to_dict(), name=name, events=json.loads(events)))
        )
    return rows


def documents(items: list[Item]) -> dict[str, Any]:
    """A statement is a document boundary. A merchant has its own lifetime."""
    index = {item.key: item for item in items}
    check(len(index) == len(items))
    pack: dict[str, Any] = {"accounts": [], "merchants": [], "statements": []}
    statements: dict[Key, dict[str, Any]] = {}
    for key, item in index.items():
        if key.kt in ("account", "merchant"):
            pack[key.kt + "s"].append(item.to_dict())
        elif key.kt == "statement":
            check(key.parent() in index)
            statements[key] = {"statement": item.to_dict(), "entries": []}
            pack["statements"].append(statements[key])
        else:
            check(key.kt == "entry")
    for key, item in index.items():
        if key.kt == "entry":
            owner = key.parent()
            if (
                owner is None
                or owner not in statements
                or item.reference("merchant") not in index
            ):
                raise Invalid("orphaned entry")
            statements[owner]["entries"].append(item.to_dict())
    return pack


def unpack(pack: dict[str, Any]) -> list[Item]:
    rows = [Item(doc) for doc in pack["accounts"]]
    for group in pack["statements"]:
        statement = Item(group["statement"])
        rows.append(statement)
        for doc in group["entries"]:
            entry = Item(doc)
            check(entry.key.parent() == statement.key)
            rows.append(entry)
    rows.extend(Item(doc) for doc in pack["merchants"])
    check(documents(rows) == pack)
    return rows


def round_trip(items: list[Item]) -> list[Item]:
    # Two independent temporary databases ensure the second read cannot use the original rows.
    with closing(connect()) as src, closing(connect()) as dst:
        import_rows(src, items)
        snapshot = json.dumps(documents(export_rows(src)), ensure_ascii=False)
        import_rows(dst, unpack(json.loads(snapshot)))
        restored = export_rows(dst)
        check(len(restored) == len(items) and set(items) == set(restored))
        return restored


def browser(items: list[Item]) -> Item:
    # A real server derives allowed account IDs from an authenticated principal.
    store = MemoryStore(items)
    endpoint = Endpoint(
        ROUTE, store, lambda key: key.parent() == STATEMENT, fields=("amountMinor", "currency")
    )
    cache = Cache(Client(ROUTE, endpoint.get))
    result = cache.get(ENTRY)
    if result is None or result != cache.get(ENTRY):
        raise Invalid("missing entry")
    return result


if __name__ == "__main__":
    restored = round_trip(loads((HERE.parent / "fixtures/items.json").read_text()))
    if "--items" in sys.argv:
        print(dumps(restored))
    elif "--documents" in sys.argv:
        print(json.dumps(documents(restored), indent=2))
    else:
        print(ROUTE.path(ENTRY))
        print(browser(restored).to_json())
