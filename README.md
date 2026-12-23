# Fjell for Python

**Source preview · Python 3.11+ · Apache-2.0.** Work with the same account entry in a
relational store, a JSON file, an object, a document or a scoped cache. The core uses
the standard library. Install from this checkout. No PyPI release is assumed.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python examples/ledger.py
python examples/journey.py
python examples/voyage.py
```

## How do two entries numbered zero stay distinct?

```python
from pathlib import Path
from fjell import Key, MemoryStore, loads

account = Key("account", "acct-7")
statement = account.child("statement", "2026-11")
entry = statement.child("entry", 0)
db = MemoryStore(loads(Path("fixtures/items.json").read_text()))
original = db.get(entry)
assert original is not None and original.reference("merchant") == Key("merchant", "m-9")
changed = original.with_fields(category="reference")
db.replace(original, changed)
assert db.get(entry) == changed
assert db.get(Key("account","acct-8").child("statement","2026-11").child("entry",0)) is None
```

The account has an independent identity. The statement and entry inherit scope through
ordered locations. The merchant is independently addressable. Read [the contract](docs/contract.md)
for the distinction between references, containment and physical storage.

## Choose a boundary

- [Ledger](examples/ledger.py) uses normalized tables and foreign keys. It writes a nested
  statement snapshot, reconstructs the rows in a second SQL session and verifies equality.
  It then projects only the allowed fields through an Endpoint, Client and Cache.
  Use --documents or --items to inspect the shapes. With the postgres extra, set
  FJELL_TEST_DSN to a disposable PostgreSQL database to use temporary PostgreSQL tables.
- [Journey](examples/journey.py) exercises create-only, conditional replacement,
  conditional deletion, verified copy, identical retry and eviction. It uses a different
  SQL mapping, an indexed document table. FileStore targets trusted POSIX directories.
- [Voyage](examples/voyage.py) is a standalone SQLite modeling exercise. The same station
  can be visited twice and each visit can have a measurement numbered zero.
- [Optional adapters](src/fjell/cloud.py) take a configured Firestore client or GCS bucket
  and a typed route. Install the firestore or gcs extra. Use a fresh namespace. One
  document per Item uses fjell/{namespace} plus the route path. Objects add .json.
  Firestore transactions and GCS generation guards protect writes. These layouts do not
  import old TypeScript paths automatically. See the [emulator playbook](docs/playbooks.md).
- [Graph API](https://github.com/fjellgrunn/graph-api) can read the exported five-item
  array. [Rust](https://github.com/fjellgrunn/rust) uses the same key corpus and file layout.

The preview is a starting point. It does not replicate all Fjell 5 filters, hooks, actions,
pagination, validation, cache invalidation or HTTP semantics. No React layer is included.

[Agent instructions](AGENTS.md) · [Playbooks](docs/playbooks.md) · [Fjell](https://getfjell.com/)
