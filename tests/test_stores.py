import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest
from journey import exercise

from fjell import (
    Cache,
    CachedStore,
    Conflict,
    Duplicate,
    FileStore,
    Invalid,
    Key,
    MemoryStore,
    SqlStore,
    copy_verified,
    loads,
    save_snapshot,
)

ITEMS = loads((Path(__file__).parent.parent / "fixtures/items.json").read_text())
ENTRY = ITEMS[2]


@pytest.fixture(params=["memory", "file", "sqlite", "cached"])
def store(request, tmp_path):
    if request.param == "file":
        yield FileStore(tmp_path)
    elif request.param == "sqlite":
        with closing(sqlite3.connect(":memory:")) as db:
            sql = SqlStore(db)
            sql.initialize()
            yield sql
    elif request.param == "cached":
        yield CachedStore(MemoryStore())
    else:
        yield MemoryStore()


def test_crud(store):
    for item in ITEMS:
        exercise(store, item)
    store.create(ENTRY)
    with pytest.raises(Invalid):
        store.replace(ENTRY, ITEMS[3])
    assert store.get(ENTRY.key) == ENTRY


def test_copy_without_destroying_data(store):
    src = MemoryStore(ITEMS)
    assert copy_verified(src, store, ENTRY.key)
    assert not copy_verified(src, store, ENTRY.key)
    other = ENTRY.with_fields(category="grocery")
    store.replace(ENTRY, other)
    with pytest.raises(Conflict):
        copy_verified(src, store, ENTRY.key)
    assert store.get(ENTRY.key) == other
    assert src.get(ENTRY.key) == ENTRY
    with pytest.raises(Conflict):
        copy_verified(src, store, Key("account", "missing"))


def test_primary_scope_and_parent_paging():
    with closing(sqlite3.connect(":memory:")) as db:
        sql = SqlStore(db)
        sql.initialize()
        for store in (sql, MemoryStore()):
            for item in ITEMS:
                store.create(item)
            assert store.children("account", None) == [ITEMS[0]]
            assert store.children("entry", None) == []
            assert store.children("entry", ITEMS[1].key, limit=1, offset=1) == [ITEMS[3]]
            other = Key("account", "acct-8").child("statement", "2026-11")
            assert store.children("entry", other) == []
            with pytest.raises(Invalid):
                store.children("entry", None, limit=0)
        db.execute("UPDATE fjell_items SET owner='' WHERE kt='entry'")
        with pytest.raises(Invalid):
            sql.get(ENTRY.key)


def test_stale_file_and_readback(tmp_path):
    store = FileStore(tmp_path)
    store.create(ENTRY)
    store.path(ENTRY.key).write_text(ITEMS[-1].to_json())
    with pytest.raises(Invalid):
        store.get(ENTRY.key)
    assert store.path(Key("name", "../../bad")).is_relative_to(tmp_path)
    save_snapshot(tmp_path / "items.json", ITEMS)
    with pytest.raises(Duplicate):
        save_snapshot(tmp_path / "items.json", [])
    assert loads((tmp_path / "items.json").read_text()) == ITEMS


def test_only_one_concurrent_file_writer(tmp_path):
    def attempt(i):
        store = FileStore(tmp_path)
        item = ENTRY.with_fields(amountMinor=i)
        try:
            store.create(item)
        except Duplicate:
            return None
        return item

    with ThreadPoolExecutor(6) as pool:
        winners = [r for r in pool.map(attempt, range(12)) if r]
    assert winners == [FileStore(tmp_path).get(ENTRY.key)]
    assert len(winners) == 1


def test_invalidation_ttl_and_capacity():
    tick = [1]
    store = MemoryStore(ITEMS)
    cache = Cache(store, ttl=2, capacity=1, clock=lambda: tick[0])
    assert cache.get(ENTRY.key) == ENTRY
    modified = ENTRY.with_fields(category="b")
    store.replace(ENTRY, modified)
    assert cache.get(ENTRY.key) == ENTRY
    tick[0] += 2
    assert cache.get(ENTRY.key) == modified
    store.remove(modified)
    cache.get(ITEMS[0].key)
    assert cache.get(ENTRY.key) is None
    store.create(ENTRY)
    assert cache.get(ENTRY.key) == ENTRY
    cache.invalidate()
    assert store.get(ENTRY.key) == ENTRY
    with pytest.raises(Invalid):
        Cache(store, ttl=0)


def test_invalidate_during_load_prevents_stale_fill():
    class DuringRead:
        calls = 0

        def get(self, key):
            self.calls += 1
            if self.calls == 1:
                cache.invalidate(key)
                return ENTRY
            return None

    cache = Cache(DuringRead())
    assert cache.get(ENTRY.key) == ENTRY
    assert cache.get(ENTRY.key) is None


def test_mismatched_reader():
    class Wrong:
        def get(self, key):
            return ITEMS[0]

    with pytest.raises(Invalid):
        Cache(Wrong()).get(ENTRY.key)


@pytest.mark.skipif(
    not os.getenv("FJELL_TEST_DSN"), reason="needs an isolated PostgreSQL connection"
)
def test_postgres():
    import psycopg

    with closing(psycopg.connect(os.environ["FJELL_TEST_DSN"])) as db:
        db.execute("CREATE TEMP TABLE fjell_session_marker (id int)")
        db.execute("SET LOCAL search_path = pg_temp")
        store = SqlStore.postgres(db)
        store.initialize()
        exercise(store, ENTRY)
        store.create(ENTRY)
        assert store.children("entry", ENTRY.key.parent()) == [ENTRY]
        db.rollback()


def test_sql_uses_original_representation_for_guard():
    import json

    with closing(sqlite3.connect(":memory:")) as db:
        store = SqlStore(db)
        store.initialize()
        store.create(ENTRY)
        db.execute("UPDATE fjell_items SET body=?", (json.dumps(ENTRY.to_dict(), indent=4),))
        edit = ENTRY.with_fields(amountMinor=107)
        store.replace(ENTRY, edit)
        assert store.get(edit.key) == edit


def test_numeric_snapshot_equality_is_recursive_and_type_safe():
    a = ENTRY.with_fields(extra=[{"value": 1, "zero": -0.0}])
    b = ENTRY.with_fields(extra=[{"zero": 0, "value": 1.0}])
    assert a == b and hash(a) == hash(b)
    assert type(b.to_dict()["extra"][0]["value"]) is float
    for changed in (True, "1", 1.0000000000000002, None):
        assert a != ENTRY.with_fields(extra=[{"value": changed, "zero": 0}])
    assert a != ENTRY.with_fields(extra=[{"value": 1}])
    assert ENTRY.with_fields(extra=[1, 2]) != ENTRY.with_fields(extra=[2, 1])


@pytest.mark.parametrize("spelling", ["-1250.0", "-1.25e3", "-125000e-2"])
def test_sql_numeric_reencoding_preserves_guards(spelling):
    with closing(sqlite3.connect(":memory:")) as db:
        store = SqlStore(db)
        store.initialize()
        store.create(ENTRY)
        body = ENTRY.to_json().replace("-1250", spelling)
        db.execute("UPDATE fjell_items SET body=?", (body,))
        assert store.get(ENTRY.key) == ENTRY
        assert not copy_verified(MemoryStore([ENTRY]), store, ENTRY.key)
        for value in (-1250.5, -1249, "-1250", True):
            different = ENTRY.with_fields(amountMinor=value)
            with pytest.raises(Conflict):
                store.replace(different, ENTRY)
            with pytest.raises(Conflict):
                store.remove(different)
        assert db.execute("SELECT body FROM fjell_items").fetchone()[0] == body
        edited = ENTRY.with_fields(category="stationery")
        store.replace(ENTRY, edited)
        assert store.get(ENTRY.key) == edited
        db.execute("UPDATE fjell_items SET body=?", (body,))
        store.remove(ENTRY)
        assert store.get(ENTRY.key) is None
