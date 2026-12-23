import json
from importlib.util import find_spec
from pathlib import Path

import fjell_core
import fjell_graph_api
import fjell_lib
import fjell_lib_sql
import fjell_router
import fjell_types
import pytest

import fjell
import fjell.cloud
from fjell import Graph, Library, MemoryStore, loads

BASE = Path(__file__).parent.parent / "fixtures"


def read(name):
    return json.loads((BASE / f"{name}.json").read_text())


def test_one_public_identity():
    assert fjell.Key is fjell_types.Key
    assert fjell.Conflict is fjell_core.Conflict
    assert Library is fjell_lib.Library
    assert Graph is fjell_graph_api.Graph
    assert fjell.SqlStore is fjell_lib_sql.SqlStore
    assert fjell.Endpoint is fjell_router.Endpoint
    with pytest.raises(AttributeError):
        _ = fjell.cloud.missing
    for backend, adapter in (("firestore", "Firestore"), ("gcs", "Gcs")):
        if find_spec("fjell_lib_" + backend):
            assert getattr(fjell.cloud, adapter).__module__ == "fjell_lib_" + backend


def test_domain_and_graph_share_items():
    rows = loads((BASE / "items.json").read_text())
    fjell.validate_snapshot(rows)
    domain = Library(
        MemoryStore(rows), lambda before, after: before is not None and after is not None
    )
    assert domain.get(rows[2].key) == rows[2]
    with pytest.raises(fjell.Invalid):
        domain.remove(rows[2])
    graph = Graph(read("schema"), rows)
    assert graph.query(read("query"), lambda _: True) == read("result")
    assert graph.query(read("query"), lambda _: False) is None
