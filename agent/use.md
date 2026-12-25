# Python integration in Python · fjell 0.1.0a2

The integrated Python checkout pins several component repositories that share the same key representation. Use it to check interaction between them.

## Check the fit

Install just the component required for a single purpose. A small key type does not require the entire integration project.

A local optional driver test covers only that driver. Keep exact Git revisions in the report because preview version labels can be shared across commits.

## Locate the implementation

In a wheel use the package's guides directory. In a source checkout start at the repository root. Verify the distribution with importlib.metadata before importing application code. The expected entry in the distributed project is `fjell/guides/AGENTS.md`. If an older artifact has no guide, compare the version and revision with the [reference checkout](https://github.com/fjellgrunn/python/tree/ab168c609eaa31b6029a15334476b50cc3904609). Use the matching guide as an external reference.

This source preview uses pinned Git revisions. Check the exact commit before relying on an API or feature.

## Start with the public surface

`pyproject.toml`, `tests/test_bridges.py`

Read the direct Git requirements for shared types and adapters. Verify the installed component versions and import locations from a fresh virtual environment before copying an umbrella example.

Find the relevant definitions in [the source map](api.md). Inspect [the source example or test](https://github.com/fjellgrunn/python/blob/ab168c609eaa31b6029a15334476b50cc3904609/tests/test_components.py) for concrete argument shapes. Confirm imports with the package's own exports. Avoid paths inside an implementation just because an example can reach them from its source checkout.

## Ask for a bounded change

Read the direct source revisions in the project metadata. Select a reader and a store from the integrated API, then exercise one typed key across both.

Keep application policy separate from what a library demonstrates. A lookup still uses the complete address and the original numeric ID after the transfer. Confirm the counterexample in [the verification guide](verify.md) before enabling the change.

## Give the agent a starting point

In a project-aware coding tool such as Claude Code, point to the exact installed directory. In ChatGPT, share the contract file, public declarations or cited test, and a small synthetic input. Omit customer data and credentials. Without a runner, ask for a test and label its result as predicted.

> Read the installed fjell manifest and FJELL_AGENT.json or the attached copies. State the revision and one reason to skip this dependency. Read the direct source revisions in the project metadata. Select a reader and a store from the integrated API, then exercise one typed key across both. First propose a failing check. Return a record from a different account or use an outdated expected value. Require a clear failure and read back the unchanged winner. Use only synthetic data. Ask before any external write or new service. Separate predictions from tests you actually ran. Show installed distribution metadata, the source revisions and the script output from an isolated virtual environment.

[Read the machine contract](../FJELL_AGENT.json) · [Open the workflow](SKILL.md)
