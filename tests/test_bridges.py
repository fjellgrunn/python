import os
import sqlite3
from contextlib import closing

import ledger
import pytest
import voyage
from ledger import ENTRY, ROUTE, STATEMENT

from fjell import Client, Endpoint, Invalid, Item, Key, MemoryStore, Registry, Response, loads

ROWS = loads((ledger.HERE.parent / "fixtures/items.json").read_text())


def test_round_trip_and_browser():
    assert ledger.round_trip(ROWS) == ROWS
    public = ledger.browser(ROWS)
    assert public.key == ENTRY
    assert set(public.to_dict()) == {"key", "events", "currency", "amountMinor"}
    assert public.to_dict()["amountMinor"] == -1250
    assert ROUTE.path(ENTRY) == "/accounts/acct-7/statements/2026-11/entries/0"
    assert ROUTE.parse(ROUTE.path(ENTRY)) == ENTRY


def test_document_mismatch_and_missing_fields():
    pack = ledger.documents(ROWS)
    pack["statements"][0]["entries"][0]["key"]["loc"][1]["lk"] = "acct-8"
    with pytest.raises(Invalid):
        ledger.unpack(pack)
    with pytest.raises(Invalid):
        ledger.documents(ROWS[:-1])
    with pytest.raises(Invalid):
        ledger.round_trip([ROWS[0].with_fields(unknown=True), *ROWS[1:]])


def test_missing_parent_foreign_key():
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            ledger.import_rows(db, [ROWS[0], *ROWS[2:]])


def test_route_types():
    for bad in [
        "/",
        ROUTE.path(ENTRY) + "/",
        ROUTE.path(ENTRY)[:-1] + "00",
        ROUTE.path(ENTRY)[:-1] + "-0",
        "/accounts/a%2Fb/statements/2026-11/entries/0",
    ]:
        with pytest.raises(Invalid):
            ROUTE.parse(bad)
    with pytest.raises(Invalid):
        ROUTE.path(STATEMENT.child("entry", "0"))
    with pytest.raises(Invalid):
        ROUTE.path(Key("account", "acct-7"))


def test_scoped_projection():
    reg = Registry()
    obj = ROWS[2].to_dict()
    obj["refs"]["merchant"]["internal"] = "secret"
    obj["events"]["created"]["by"] = ROWS[0].key.to_dict()
    reg.register(("entry", "statement", "account"), MemoryStore([Item(obj)]))
    with pytest.raises(Invalid):
        reg.register(("entry", "statement", "account"), MemoryStore())
    with pytest.raises(Invalid):
        reg.get(ROWS[0].key)
    path = ROUTE.path(ENTRY)
    denied = Endpoint(ROUTE, reg, lambda k: False, fields=())
    assert denied.get(path).status == 404
    assert denied.get("bad").status == 400
    assert Client(ROUTE, denied.get).get(ENTRY) is None
    public = Endpoint(
        ROUTE, reg, lambda k: k.kt == "entry", fields=("currency",), refs=("merchant",)
    )
    response = public.get(path)
    assert response.headers["Cache-Control"] == "private, no-store"
    assert "refs" not in response.body and "by" not in response.body
    full = Endpoint(ROUTE, reg, lambda k: True, fields=(), refs=("merchant",))
    assert Item.from_json(full.get(path).body).reference("merchant") == ROWS[-1].key
    assert "secret" not in full.get(path).body
    with pytest.raises(Invalid):
        Endpoint(ROUTE, reg, lambda k: True, fields=("events",))
    with pytest.raises(Invalid):
        Client(ROUTE, lambda p: Response(200, ROWS[3].to_json())).get(ENTRY)
    with pytest.raises(OSError):
        Client(ROUTE, lambda p: Response(500, "secret")).get(ENTRY)


def test_voyage():
    voyage.main()


@pytest.mark.parametrize(
    ("name", "env"),
    [("firestore", "FIRESTORE_EMULATOR_HOST"), ("gcs", "STORAGE_EMULATOR_HOST")],
)
def test_emulators(name, env):
    if not os.getenv(env):
        pytest.skip("local emulator required")
    from emulators import readers, round_trip
    from journey import exercise

    assert round_trip(name) == ROWS
    exercise(readers(name)["entry"], ROWS[2])
