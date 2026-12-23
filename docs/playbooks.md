# Agent playbooks

## Add a storage adapter

1. Implement Store.get, create, replace and remove. Require the complete key on every
   lookup. Verify the stored key before returning an Item. Avoid unguarded read-then-write.
2. Use a native create precondition. For replace and remove, check expected content and
   guard the subsequent mutation with a transaction, lock or native version precondition.
3. Run examples/journey.py’s exercise against an isolated empty key. Race two writers.
   Confirm one winner, a stale-write conflict, a stale-delete conflict and no tenant leak.
   Only advertise Collection if queries and paging have separate tests.
4. Document driver versions, credentials required by the host, storage limits and any
   unsupported data shapes. Keep capability changes explicit.

## Verify a transfer

1. Work on synthetic records or a disposable, authorized copy. Record the source of
   truth, schema version, snapshot boundary, allowed fields, reference targets and scopes.
2. Run the ledger example. Compare full parsed records, including parent order, ID
   types, references, event timestamps and missing vs null values. Check aggregate
   totals separately. Run the same test on two accounts whose entry number is zero.
3. Create the destination first. Read it back uncached. On Duplicate, check full equality.
   A conflict can leave a destination copy. Stop and reconcile, never delete the source.
4. Verify pagination and negative reads under a second scope. Exercise rollback by
   discarding the disposable destination and reading the unchanged source. A real cutover
   needs change capture or a write pause and a separately authorized retirement plan.

## Add a read endpoint

Register the type path once. Specify each collection and ID type root first. Deny by
default and authorize every referenced key separately. Test missing and unauthorized
records, malformed paths, a poisoned reader, private fields and stale cache invalidation.
Reject projections used as full replacements. Run tests/test_bridges.py.

## Run emulator checks

Use throwaway, loopback-only services. Start the Firestore emulator on 127.0.0.1:8787
with project demo-fjell. Start fake-gcs-server on 127.0.0.1:8788 in memory with its
external URL set to http://127.0.0.1:8788. Use an isolated PostgreSQL database if desired.

```sh
python -m pip install -e '.[dev,postgres,firestore,gcs]'
export FIRESTORE_EMULATOR_HOST=127.0.0.1:8787
export STORAGE_EMULATOR_HOST=http://127.0.0.1:8788
python examples/journey.py --emulators
python examples/emulators.py firestore
python examples/emulators.py gcs
python -m pytest --cov=fjell --cov-branch
```

The harness uses anonymous SDK clients and fresh namespaces. It exercises operation
semantics, not production IAM, latency or billing. Stop and discard the emulators after
the run. Never substitute a live project or bucket for an emulator.

## Follow a component change

Use the [component ownership table](components.md) to find the source and revision.
Run that component's own tests before exercising the corresponding example here.
For graph changes compare the account projection with the TypeScript fixture. Test
a denied merchant even if the caller has full statement access. For cloud changes
use the component's pinned emulator script. Exercise concurrent writes between a
successful read and a conditional replace or delete.

## Round-trip documents and objects between languages

Check out the [Python](https://github.com/fjellgrunn/python) and
[Rust](https://github.com/fjellgrunn/rust) integration repositories side by side
as `python` and `rust`. Install Python with the firestore and gcs extras.
Use isolated emulators only. With the servers running on the ports below, execute
these four commands from their shared parent directory in the same shell.

```sh
export FIRESTORE_EMULATOR_HOST=127.0.0.1:8787
export STORAGE_EMULATOR_HOST=http://127.0.0.1:8788
ns=$(python python/examples/cloud_exchange.py)
cargo run --manifest-path rust/Cargo.toml --locked --features firestore,gcs --example cloud_exchange -- "$ns" edit
python python/examples/cloud_exchange.py --confirm "$ns"
cargo run --manifest-path rust/Cargo.toml --locked --features firestore,gcs --example cloud_exchange -- "$ns" verify
```

Python writes five Items to both services. Rust reads each one, changes the category
of entry zero, rejects a stale delete and creates a second entry zero under another
account. Python verifies those changes, rejects a stale write, confirms the category
and removes only the second copy. Rust reads both stores again to check the outcome.
Discard the emulators with their disposable fixtures.

To start and stop both emulators around a test command, use the two
[Firestore](https://github.com/fjellgrunn/rust-lib-firestore/blob/main/tests/with-emulator.sh)
and [GCS](https://github.com/fjellgrunn/rust-lib-gcs/blob/main/tests/with-emulator.sh)
scripts from the component repositories. Each script runs its arguments as a command
and stops only the container it started. For example, put the commands above in a
local `exchange.sh` with `set -eu` and run
`bash rust-lib-firestore/tests/with-emulator.sh bash rust-lib-gcs/tests/with-emulator.sh bash exchange.sh`.
Use a clean checkout and reserve both ports first.
