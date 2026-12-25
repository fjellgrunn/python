# Verify fjell 0.1.0a2

## Reproduce from source

[Baseline 0.1.0a2 at ab168c609eaa](https://github.com/fjellgrunn/python/tree/ab168c609eaa31b6029a15334476b50cc3904609) · [Evidence file](https://github.com/fjellgrunn/python/blob/ab168c609eaa31b6029a15334476b50cc3904609/tests/test_components.py)

Run source checks only from a clean, trusted checkout. An installed package may omit the test suite. Read the test file, fixtures, hooks and service requirements before running any commands. Installation may download dependencies and execute project build steps.

Start in a fresh Python 3.11+ virtual environment with Git available. Read skipped-test reasons. A skipped service case gives no backend result.

```sh
python -m pip install -e '.[dev]'
python -m pip check
python -m pytest -q tests/test_components.py
```

## Test the consumer separately

The following is a proposed application exercise. The linked source check covers one part of the problem. It cannot certify the consuming application.

1. Read the direct source revisions in the project metadata. Select a reader and a store from the integrated API, then exercise one typed key across both.
2. **Observe success.** A lookup still uses the complete address and the original numeric ID after the transfer.
3. **Break one assumption.** Return a record from a different account or use an outdated expected value. Require a clear failure and read back the unchanged winner.
4. **Check the boundary.** A local optional driver test covers only that driver. Keep exact Git revisions in the report because preview version labels can be shared across commits.

Start with an assertion that fails for the intended reason. A missing tool, permission failure or skipped case cannot serve as that failure. Restore the correct implementation, repeat both checks and keep the failing fixture in the suite.

## Handoff

Show installed distribution metadata, the source revisions and the script output from an isolated virtual environment.

Record the revision, runtime, command, exit status and skipped services. Separate the observed baseline, the observed application result and what remains unverified. Stop when the version or surface differs from the one reviewed. Request an updated source reference before proceeding.

[Integration](use.md) · [Machine contract](../FJELL_AGENT.json)
