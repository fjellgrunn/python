# The portable Item profile

This preview implements a subset of the [Fjell 5 model](https://github.com/fjellgrunn/types/tree/v5.0.0/src).
It is a storage and wire contract, independent of package naming and programming language.

## What identifies an Item?

An Item carries a key and managed events along with its fields. A primary Item (PItem)
can be located with just a kind and an ID. A contained Item (CItem) also needs every
containing ID. A reference points to another Item without changing the source key.

The test ledger contains two independently identified things, an account and a merchant.
A statement belongs to one account. An entry belongs to one statement. Two entries
reference the same merchant. Reassigning the merchant preserves the entry key. Moving
the entry to another statement changes its identity.

```json
{
  "key": {
    "kt": "entry",
    "pk": 0,
    "loc": [{"kt":"statement","lk":"2026-11"},{"kt":"account","lk":"acct-7"}]
  },
  "amountMinor": -1250,
  "currency": "USD",
  "category": "books",
  "refs": {"merchant":{"key":{"kt":"merchant","pk":"m-9"}}},
  "events": {
    "created":{"at":"2026-11-02T09:15:00.000Z"},
    "updated":{"at":"2026-11-02T09:15:00.000Z"},
    "deleted":{"at":null}
  }
}
```

- A primary key omits loc. A contained key includes one to five locations, nearest
  first. The key's own ID uses pk. Each ancestor uses lk. No extra key members.
- Kind names start with an ASCII letter and contain at most 64 ASCII letters, digits,
  dashes and underscores. Object prototype names and prototype are reserved.
- IDs use nonempty Unicode strings up to 256 scalar values or signed integers in
  ±9,007,199,254,740,991. No booleans, fractions or type coercion. Numeric zero is valid.
  The string "0" has a different token. Route segments use a narrower alphabet
  (letters, digits, dash and underscore), with a single ID type per position.
- Keys have a stable, compact JSON token. Entry zero has the token
  `["entry",0,["statement","2026-11"],["account","acct-7"]]`. Preserve location order
  and Unicode. Do not parse tokens with string splitting. Some upstream caches normalize
  string and numeric IDs. Pick one ID type per route before using those caches.
- Events use UTC ISO strings with exactly milliseconds, including created and updated.
  Deleted is an event whose at field can be null. The TypeScript runtime uses Date.
  Use an explicit conversion when crossing the wire. Writers own timestamps, actors
  and deletion policy. The preview validates the event envelope, not business chronology.
- Refs are named objects with a key. Aggs are named arrays of keyed objects. Treat
  populated copies as derived data. The library does not load or enforce relationships.
- Use JSON data with bounded nesting and portable numeric magnitude. Use integer minor
  units or strings for money. For exact cross-language comparisons avoid floats, negative
  zero and relying on object order. Validate payload size and schema before parsing large
  inputs. The bundled snapshot parser rejects repeated JSON properties and duplicate keys.

## Operations and their limits

| Operation | Success | Failure |
| --- | --- | --- |
| create | A previously unused key now names the supplied Item | Duplicate leaves the winner alone |
| get | A matching Item or absence | Corrupt identity and backend errors propagate |
| replace | Full snapshot matches the expected content and the key stays fixed | Conflict on absent or changed data |
| remove | Hard delete the matching snapshot only | Conflict on absent or changed data |
| copy_verified | True for a new copy, false for a verified identical retry | Conflict if missing, diverged or changed during verification |

Snapshot equality compares parsed JSON recursively. Object member order and number
spelling are immaterial. For example, -1250, -1250.0 and -1.25e3 compare equal.
Array order matters. Booleans, strings and numbers remain distinct, including false,
"0" and 0. Fractional numbers use IEEE 754 binary64 with no tolerance. Store exact
decimals as strings when rounding would lose information. Key validation runs first
and accepts only integer and string IDs.

Check equality on full authoritative Items. A projection is not sufficient for replacement.
A content guard cannot detect A → B → A. Include a server-managed, non-reused revision when
the intervening edit matters. An I/O failure can leave the outcome unknown. Read back before
retrying. No automatic upsert, cascade, distributed transaction or source deletion.

The file layout is shared by both ports. Compute the SHA-256 hex digest of the UTF-8 key
token. The first two hex characters select a directory containing the complete digest with
a .json extension. Verify the key inside the file. Use a private, trusted local directory
with cooperating writers, hard links, atomic replacement and advisory locks. The file
store has one directory lock. Do not point it at a legacy @fjell/lib-fs tree or promise
protection against arbitrary external writers, network filesystems or power loss.

The SQL adapters share the fjell_items table. A typed token identifies each row and
(kt, owner, token) indexes direct children. The owner is the parent token or an empty
string for primaries. A conditional write checks parsed content, then matches the stored
body and identity in its SQL predicate. The caller controls transactions and must commit.
This table stores documents. A normalized schema requires an explicit domain mapping.
Memory and SQL also support children with a page size of 1–1,000 and offset 0–1,000,000
in lexical token order. Other readers promise no universal scan.

Use a separate cache for every authorization scope and projection. Never use cached values
as proof of migration. The cache expires entries on access and evicts least recently
used entries at capacity. Forwarded writes invalidate the key. Writes elsewhere require
explicit invalidation or waiting for expiry. Clear the entire scope on sign-out.

The registered GET endpoint projects only selected scalar properties, managed event times
and explicitly allowed reference keys. It hides missing, denied and deleted records behind
404 and rejects malformed paths with 400. A host application supplies authentication,
scope, transport security, timeouts and safe error mapping. Use private, no-store headers.
There are no remote mutation routes in this preview.

## Additional readers and adapters

The [component list](components.md) identifies the implementation of each contract.
Both ports use a dedicated `fjell/{namespace}` prefix and a typed route for the preview
Firestore and GCS layouts. GCS adds `.json` to the complete name. Check event strings,
field restrictions and identifier types before changing adapters. The caller supplies an
authenticated SDK or HTTP transport. Check permissions separately. Use a distinct prefix
for each incompatible route. Neither adapter discovers old layouts or migrates data.

The graph reader projects an ordered snapshot through a server-defined schema. It
authorizes each visited key and paginates each parent's visible matches independently.
The host must scope source access, select a stable snapshot and decide whether deleted
records belong in that snapshot. A graph response is a view and cannot reconstruct
unselected Item fields.
