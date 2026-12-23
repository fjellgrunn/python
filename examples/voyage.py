#!/usr/bin/env python3
"""A local model demonstration, not a Fjell adapter. Run: python3 voyage.py"""

import json
import sqlite3

STAMP = "2026-07-01T09:00:00.000Z"
EVENTS = {"created": {"at": STAMP}, "updated": {"at": STAMP}, "deleted": {"at": None}}


def database():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
      CREATE TABLE voyages (id INTEGER PRIMARY KEY, name TEXT NOT NULL, events TEXT NOT NULL);
      CREATE TABLE stations (id INTEGER PRIMARY KEY, name TEXT NOT NULL, events TEXT NOT NULL);
      CREATE TABLE visits (
        voyage_id INTEGER NOT NULL, id INTEGER NOT NULL, station_id INTEGER NOT NULL,
        events TEXT NOT NULL, PRIMARY KEY (voyage_id,id),
        FOREIGN KEY (voyage_id) REFERENCES voyages(id),
        FOREIGN KEY (station_id) REFERENCES stations(id));
      CREATE INDEX visits_by_station ON visits(station_id, voyage_id, id);
      CREATE TABLE measurements (
        voyage_id INTEGER NOT NULL, visit_id INTEGER NOT NULL, id INTEGER NOT NULL,
        kind TEXT NOT NULL, value REAL NOT NULL, unit TEXT NOT NULL, events TEXT NOT NULL,
        PRIMARY KEY (voyage_id,visit_id,id),
        FOREIGN KEY (voyage_id,visit_id) REFERENCES visits(voyage_id,id));
    """)
    return db


def key(kt, pk, *loc):
    result = {"kt": kt, "pk": pk}
    if loc:
        result["loc"] = [{"kt": t, "lk": i} for t, i in loc]
    return result


def snapshot(db):
    result = []
    for row in db.execute("SELECT * FROM voyages ORDER BY id"):
        result.append(
            {
                "key": key("voyage", row["id"]),
                "name": row["name"],
                "events": json.loads(row["events"]),
            }
        )
    for row in db.execute("SELECT * FROM stations ORDER BY id"):
        result.append(
            {
                "key": key("station", row["id"]),
                "name": row["name"],
                "events": json.loads(row["events"]),
            }
        )
    for row in db.execute("SELECT * FROM visits ORDER BY voyage_id,id"):
        result.append(
            {
                "key": key("visit", row["id"], ("voyage", row["voyage_id"])),
                "refs": {"station": {"key": key("station", row["station_id"])}},
                "events": json.loads(row["events"]),
            }
        )
    for row in db.execute("SELECT * FROM measurements ORDER BY voyage_id,visit_id,id"):
        result.append(
            {
                "key": key(
                    "measurement",
                    row["id"],
                    ("visit", row["visit_id"]),
                    ("voyage", row["voyage_id"]),
                ),
                "kind": row["kind"],
                "value": row["value"],
                "unit": row["unit"],
                "events": json.loads(row["events"]),
            }
        )
    return result


def require_key(k, kt, parents):
    if not isinstance(k, dict) or k.get("kt") != kt or type(k.get("pk")) is not int:
        raise ValueError(f"invalid {kt} key")
    if set(k) != ({"kt", "pk", "loc"} if parents else {"kt", "pk"}):
        raise ValueError(f"invalid fields for {kt}")
    loc = k.get("loc", [])
    if not isinstance(loc, list) or len(loc) != len(parents):
        raise ValueError(f"invalid {kt} locations")
    for entry, parent in zip(loc, parents, strict=True):
        if (
            not isinstance(entry, dict)
            or set(entry) != {"kt", "lk"}
            or entry["kt"] != parent
            or type(entry["lk"]) is not int
        ):
            raise ValueError(f"invalid {kt} parent order or identifier")
    return k["pk"], [entry["lk"] for entry in loc]


def load_json(db, text):
    """Import the example's numeric-ID Item snapshots transactionally."""
    items = json.loads(text)
    if not isinstance(items, list):
        raise ValueError("expected an array of Items")
    order = {"voyage": 0, "station": 1, "visit": 2, "measurement": 3}
    if any(
        not isinstance(item, dict)
        or not isinstance(item.get("key"), dict)
        or item["key"].get("kt") not in order
        for item in items
    ):
        raise ValueError("unknown Item type")
    with db:
        for item in sorted(items, key=lambda item: order[item["key"]["kt"]]):
            kt = item["key"]["kt"]
            parents = {
                "voyage": [],
                "station": [],
                "visit": ["voyage"],
                "measurement": ["visit", "voyage"],
            }[kt]
            pk, loc = require_key(item["key"], kt, parents)
            events = json.dumps(item["events"], sort_keys=True)
            if kt in ("voyage", "station"):
                table = "voyages" if kt == "voyage" else "stations"
                db.execute(f"INSERT INTO {table} VALUES (?,?,?)", (pk, item["name"], events))
            elif kt == "visit":
                station, _ = require_key(item["refs"]["station"]["key"], "station", [])
                db.execute("INSERT INTO visits VALUES (?,?,?,?)", (loc[0], pk, station, events))
            else:
                db.execute(
                    "INSERT INTO measurements VALUES (?,?,?,?,?,?,?)",
                    (loc[1], loc[0], pk, item["kind"], item["value"], item["unit"], events),
                )


def move(db, voyage, source_visit, measurement, destination_visit, expected_station):
    """Move only between visits of the explicitly expected station on one voyage."""
    with db:
        source = db.execute(
            "SELECT station_id FROM visits WHERE voyage_id=? AND id=?", (voyage, source_visit)
        ).fetchone()
        target = db.execute(
            "SELECT station_id FROM visits WHERE voyage_id=? AND id=?",
            (voyage, destination_visit),
        ).fetchone()
        if (
            source is None
            or target is None
            or source[0] != expected_station
            or target[0] != expected_station
        ):
            raise ValueError("source/destination station mismatch or missing visit")
        row = db.execute(
            "SELECT kind,value,unit,events FROM measurements WHERE voyage_id=? AND visit_id=? AND id=?",
            (voyage, source_visit, measurement),
        ).fetchone()
        if row is None:
            raise ValueError("source measurement not found")
        db.execute(
            "INSERT INTO measurements VALUES (?,?,?,?,?,?,?)",
            (voyage, destination_visit, measurement, *row),
        )
        db.execute(
            "DELETE FROM measurements WHERE voyage_id=? AND visit_id=? AND id=?",
            (voyage, source_visit, measurement),
        )


def main():
    source = database()
    e = json.dumps(EVENTS, sort_keys=True)
    with source:
        source.execute("INSERT INTO voyages VALUES (?,?,?)", (0, "Northlight", e))
        source.executemany(
            "INSERT INTO stations VALUES (?,?,?)", [(17, "Ice edge", e), (23, "Shelf break", e)]
        )
        source.executemany(
            "INSERT INTO visits VALUES (?,?,?,?)", [(0, 1, 17, e), (0, 2, 17, e), (0, 3, 23, e)]
        )
        source.executemany(
            "INSERT INTO measurements VALUES (?,?,?,?,?,?,?)",
            [
                (0, 1, 0, "water temperature", -1.4, "°C", e),
                (0, 2, 0, "water temperature", -1.1, "°C", e),
            ],
        )
    original = snapshot(source)
    wire = json.dumps(original, ensure_ascii=False, sort_keys=True)
    restored = database()
    load_json(restored, wire)
    assert snapshot(restored) == original
    visits = restored.execute(
        "SELECT id FROM visits WHERE voyage_id=0 AND station_id=17 ORDER BY id"
    ).fetchall()
    assert [r[0] for r in visits] == [1, 2]
    zeros = restored.execute(
        "SELECT visit_id,id FROM measurements WHERE voyage_id=0 AND id=0 ORDER BY visit_id"
    ).fetchall()
    assert [tuple(r) for r in zeros] == [(1, 0), (2, 0)]
    before = snapshot(restored)
    try:
        move(restored, 0, 1, 0, 3, 17)
    except ValueError as exc:
        assert "mismatch" in str(exc)
    else:
        raise AssertionError("mismatched move unexpectedly succeeded")
    assert snapshot(restored) == before
    try:
        move(restored, 0, 1, 0, 2, 17)
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("collision unexpectedly succeeded")
    assert snapshot(restored) == before
    try:
        with restored:
            restored.execute(
                "INSERT INTO measurements VALUES (?,?,?,?,?,?,?)",
                (0, 999, 1, "test", 0, "°C", e),
            )
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("missing visit unexpectedly accepted")
    assert snapshot(restored) == before
    print(f"PASS: SQLite → JSON → SQLite: {len(original)} Items preserved")
    print("PASS: station 17 revisited as visits 1 and 2; each has measurement ID 0")
    print("PASS: mismatched-station move rejected without changes")
    print("PASS: destination collision and missing-parent insert rejected without changes")
    source.close()
    restored.close()


if __name__ == "__main__":
    main()
