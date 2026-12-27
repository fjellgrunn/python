# Fjell for Python

Fjell provides Python types for records and keys, storage adapters, validation and a client API. This integration project pins 15 components and tests how they work together. You can use [the key types](https://github.com/fjellgrunn/python-types) or [the SQL adapter](https://github.com/fjellgrunn/python-lib-sql) independently.

**Source preview 0.1.0a2.** Install the project from source with Python 3.11+ and Git. The examples below use the repository’s fixtures. The first install needs network access.

[Component versions](docs/components.md) · [Key and storage contract](docs/contract.md) · [SQLite QuickStart](https://getfjell.com/getting-started.html?language=python#sqlite) · [Language support](https://getfjell.com/languages.html?language=python#matrix)

## Run the examples

Use a POSIX shell. The [ledger example](examples/ledger.py) creates temporary SQLite tables in memory, copies the rows to JSON, rebuilds the tables and reads one entry through a local API and cache. Leave `FJELL_TEST_DSN` unset for SQLite.

```sh
git clone https://github.com/fjellgrunn/python.git fjell-python
cd fjell-python
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python examples/ledger.py
```

The ledger example prints a route ending in `/entries/0` and a JSON response with `amountMinor` set to `-1250` and `currency` set to `USD`.

<a id="how-do-two-entries-numbered-zero-stay-distinct"></a>

To run the other local examples, use `python examples/journey.py` and `python examples/voyage.py`.

## Read and replace a record

Save this code as `examples/entry_read.py` in the checkout and run `python examples/entry_read.py` from the project root.

```python
from pathlib import Path
from fjell import Key, MemoryStore, loads

account = Key("account", "acct-7")
statement = account.child("statement", "2026-11")
entry = statement.child("entry", 0)
db = MemoryStore(loads(Path("fixtures/items.json").read_text()))

original = db.get(entry)
assert original is not None
assert original.reference("merchant") == Key("merchant", "m-9")
assert original.to_dict()["amountMinor"] == -1250

other = Key("account", "acct-8").child("statement", "2026-11")
assert db.get(other.child("entry", 0)) is None

changed = original.with_fields(category="reference")
db.replace(original, changed)
assert db.get(entry) == changed
print(changed.to_dict()["category"])
```

The program prints `reference`. It changes the category of entry `0` for account `acct-7` and statement `2026-11` in memory. The same entry number under `acct-8` has no record in this fixture. Its merchant is an independent reference.

`replace` requires the previously read Item. If another writer has changed the record, read it again and resolve the conflict before retrying.

<a id="choose-a-boundary"></a>

## Storage and API examples

- [Ledger](examples/ledger.py) uses normalized tables and foreign keys. It writes a nested
  statement snapshot, reconstructs the rows in a second SQL session and verifies equality.
  It then projects only the allowed fields through an Endpoint, Client and Cache.
  Use `--documents` or `--items` to inspect the shapes. With the postgres extra, set
  `FJELL_TEST_DSN` to a disposable PostgreSQL database to use temporary PostgreSQL tables.
- [Conditional writes](examples/journey.py) exercises create-only, conditional replacement,
  conditional deletion, verified copy, identical retry and eviction. It uses a different
  SQL mapping, an indexed document table. FileStore targets trusted POSIX directories.
- [Nested measurements](examples/voyage.py) is a standalone SQLite modeling exercise. The same station
  can be visited twice and each visit can have a measurement numbered zero.
- [Optional adapters](src/fjell/cloud.py) take a configured Firestore client or GCS bucket
  and a typed route. Install the firestore or gcs extra. Use a fresh namespace. One
  document per Item uses fjell/{namespace} plus the route path. Objects add .json.
  Firestore transactions and GCS generation guards protect writes. These layouts do not
  import old TypeScript paths automatically. See the [emulator playbook](docs/playbooks.md).
- [Python graph API](https://github.com/fjellgrunn/python-graph-api) projects the same five-item
  array as the [TypeScript graph](https://github.com/fjellgrunn/graph-api). [Rust](https://github.com/fjellgrunn/rust) uses the same key corpus and file layout.

The preview covers a subset of the Fjell 5 filters, hooks, actions,
pagination, validation, cache invalidation or HTTP semantics. No React layer is included.

[Agent instructions](AGENTS.md) · [Playbooks](docs/playbooks.md) · [Fjell](https://getfjell.com/)
