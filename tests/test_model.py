import json
from pathlib import Path

import pytest

from fjell import Invalid, Item, Key, Location, dumps, loads

FIXTURES = Path(__file__).parent.parent / "fixtures"
ITEMS = loads((FIXTURES / "items.json").read_text())
KEYS = json.loads((FIXTURES / "keys.json").read_text())


@pytest.mark.parametrize("case", KEYS["valid"])
def test_portable_keys(case):
    key = Key.from_dict(case["key"])
    assert key.token() == case["token"]
    assert key.to_dict() == case["key"]
    if key.loc:
        assert key.parent().child(key.kt, key.pk) == key
    else:
        assert key.parent() is None


@pytest.mark.parametrize("raw", KEYS["invalid"])
def test_invalid_keys(raw):
    with pytest.raises(Invalid):
        Key.from_dict(raw)


def test_child_depth_and_types():
    key = Key("a", "0")
    assert key != Key("a", 0)
    for _ in range(5):
        key = key.child("b", 0)
    with pytest.raises(Invalid):
        key.child("c", 1)
    with pytest.raises(Invalid):
        Key("a", False)
    with pytest.raises(Invalid):
        Location("x", "")


def test_envelope_immutable():
    item = ITEMS[2]
    original = item.to_dict()
    copy = Item(original)
    original["key"]["loc"].reverse()
    assert copy == item
    assert copy.to_dict() != original
    assert copy.reference("merchant") == ITEMS[-1].key
    assert copy.reference("absent") is None
    assert loads(dumps(ITEMS)) == ITEMS
    assert item.with_fields(aggs={"shops": [{"key": ITEMS[-1].key.to_dict()}]}).key == item.key
    with pytest.raises(Invalid):
        item.with_fields(key=ITEMS[0].key.to_dict())
    with pytest.raises(Invalid):
        dumps([item, item])
    with pytest.raises(Invalid):
        loads("[" + item.to_json() + "," + item.to_json() + "]")


@pytest.mark.parametrize(
    "text", ["{}", "null", "[", '[{"a":1,"a":2}]', "[false]", '[{"n":NaN}]']
)
def test_bad_snapshot(text):
    with pytest.raises(Invalid):
        loads(text)


@pytest.mark.parametrize(
    "changes",
    [
        {"events": {}},
        {"refs": {"a": {"key": {}}}},
        {"aggs": {"a": {}}},
        {"refs": None},
        {"amountMinor": float("nan")},
        {"n": 2**53},
        {"n": b"x"},
        {"aggs": {"b": [{}]}},
    ],
)
def test_invalid_data(changes):
    with pytest.raises(Invalid):
        ITEMS[2].with_fields(**changes)


@pytest.mark.parametrize(
    "at", [None, "", 0, "2026-02-30T10:00:00.000Z", "2026-02-20T24:00:00.000Z", "2026-01-01"]
)
def test_invalid_time(at):
    data = ITEMS[2].to_dict()
    data["events"]["created"]["at"] = at
    with pytest.raises(Invalid):
        Item(data)
