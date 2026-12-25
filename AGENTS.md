# Using fjell 0.1.0a2 with an agent

The integrated Python checkout pins several component repositories that share the same key representation. Use it to check interaction between them.

**Read first.** Open [FJELL_AGENT.json](FJELL_AGENT.json) beside this file. Check `distribution` against the application before selecting `pyproject.toml`, `tests/test_bridges.py`. This source preview uses pinned Git revisions. Check the exact commit before relying on an API or feature.

Read the direct Git requirements for shared types and adapters. Verify the installed component versions and import locations from a fresh virtual environment before copying an umbrella example.

**Skip it when appropriate.** Install just the component required for a single purpose. A small key type does not require the entire integration project.

**First test.** Return a record from a different account or use an outdated expected value. Require a clear failure and read back the unchanged winner.

Choose the [API references](agent/api.md), [integration guide](agent/use.md), [verification steps](agent/verify.md) or [task instructions](agent/SKILL.md). Use the source instructions only in a matching checkout. This guidance grants no access or permission to change a service.

---

## Working in the source repository

The following project notes apply to the source checkout. Some commands and links refer to tests or tools omitted from installed packages. Check the cited revision before comparing results.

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
