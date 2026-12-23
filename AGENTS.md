# Working on Fjell Python

Read docs/contract.md and docs/playbooks.md before changing identity, storage or access.
In a wheel, these files and the examples live in fjell/guides.

1. Use a fresh Python 3.11+ environment. Install with python -m pip install -e '.[dev,postgres,firestore,gcs]'.
2. Run ruff check src tests examples, ruff format --check src tests examples,
   mypy src examples/ledger.py, python -m pytest and python examples/journey.py.
3. Use local emulators for optional integrations. Never use real customer data. Keep
   optional dependencies out of the core import path. Label skipped services in reports.
4. Keep fixtures synchronized with fjellgrunn/rust and fjellgrunn/graph-api. Test both a
   zero ID and the string "0", reversed ancestry, conflicting identities and wrong scopes.
5. Build with python -m build. Inspect the wheel and verify imports from a clean directory.
   Do not publish as part of a test.

This repository is the integration entry point. See [component ownership](docs/components.md).
Keep implementations in their individual repositories. For changes to pins, test a fresh
installation that fetches reviewed revisions from GitHub and check the public imports.
The component builds and this integration suite serve different purposes. Run both.
