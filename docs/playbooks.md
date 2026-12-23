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
