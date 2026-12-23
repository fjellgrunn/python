# Component repositories

This integration package brings together independently developed Fjell components. Each source repository owns its implementation, verification workflow, agent guidance and playbooks. Use Git to fetch this preview. The links below record the revisions used here.

| Component | Responsibility | Revision | Build history |
| --- | --- | --- | --- |
| [python-types](https://github.com/fjellgrunn/python-types) | Item, key, identity and wire data | [deb16285d](https://github.com/fjellgrunn/python-types/commit/deb16285d7f57ea5e4dc99bd98cae6e60ede4511) | [CI](https://github.com/fjellgrunn/python-types/actions) |
| [python-logging](https://github.com/fjellgrunn/python-logging) | Operation and outcome logging | [e883770bd](https://github.com/fjellgrunn/python-logging/commit/e883770bd29160a8bf5370c15a8b6988415ddb27) | [CI](https://github.com/fjellgrunn/python-logging/actions) |
| [python-validation](https://github.com/fjellgrunn/python-validation) | Coordinates and snapshot checks | [f35f435b9](https://github.com/fjellgrunn/python-validation/commit/f35f435b939695f5b3b4d2dd4ee6f919e76302f2) | [CI](https://github.com/fjellgrunn/python-validation/actions) |
| [python-core](https://github.com/fjellgrunn/python-core) | Reader, Store, Collection and verified copy | [a52f559c3](https://github.com/fjellgrunn/python-core/commit/a52f559c3d45a30109ca53cae544a382e5309e34) | [CI](https://github.com/fjellgrunn/python-core/actions) |
| [python-registry](https://github.com/fjellgrunn/python-registry) | Scoped reader lookup | [cae8657bd](https://github.com/fjellgrunn/python-registry/commit/cae8657bd393d78ae7a17c924be76a0054dab63a) | [CI](https://github.com/fjellgrunn/python-registry/actions) |
| [python-lib](https://github.com/fjellgrunn/python-lib) | Memory store and domain write policy | [de490f713](https://github.com/fjellgrunn/python-lib/commit/de490f7139c5bb06c2ad94a1c955e20b31ee093d) | [CI](https://github.com/fjellgrunn/python-lib/actions) |
| [python-lib-fs](https://github.com/fjellgrunn/python-lib-fs) | Guarded filesystem store | [0fe32363c](https://github.com/fjellgrunn/python-lib-fs/commit/0fe32363c9d360e31f6ad09454b572d5aa213c83) | [CI](https://github.com/fjellgrunn/python-lib-fs/actions) |
| [python-lib-sql](https://github.com/fjellgrunn/python-lib-sql) | PostgreSQL and SQLite stores | [f3514bd8d](https://github.com/fjellgrunn/python-lib-sql/commit/f3514bd8d2bae6df3c2cd7302bc0349d8c1404b3) | [CI](https://github.com/fjellgrunn/python-lib-sql/actions) |
| [python-lib-firestore](https://github.com/fjellgrunn/python-lib-firestore) | Document store | [4e9c825a0](https://github.com/fjellgrunn/python-lib-firestore/commit/4e9c825a0abc87eccd5b9368979a674735c71f24) | [CI](https://github.com/fjellgrunn/python-lib-firestore/actions) |
| [python-lib-gcs](https://github.com/fjellgrunn/python-lib-gcs) | Object store | [72984c151](https://github.com/fjellgrunn/python-lib-gcs/commit/72984c151f6ba032e56a2f632e6cec3fd06e0024) | [CI](https://github.com/fjellgrunn/python-lib-gcs/actions) |
| [python-http-api](https://github.com/fjellgrunn/python-http-api) | Typed route and response | [0d920b3f0](https://github.com/fjellgrunn/python-http-api/commit/0d920b3f0a9ebc4cf7beefa4ae684ddbc1a02167) | [CI](https://github.com/fjellgrunn/python-http-api/actions) |
| [python-client-api](https://github.com/fjellgrunn/python-client-api) | Injected GET transport | [62aed8f16](https://github.com/fjellgrunn/python-client-api/commit/62aed8f16879e490c31690ef43a61b5baca04846) | [CI](https://github.com/fjellgrunn/python-client-api/actions) |
| [python-router](https://github.com/fjellgrunn/python-router) | Authorized GET projection | [7b978cc3b](https://github.com/fjellgrunn/python-router/commit/7b978cc3b2605e10f9aa390e633394d8adbc7471) | [CI](https://github.com/fjellgrunn/python-router/actions) |
| [python-cache](https://github.com/fjellgrunn/python-cache) | Scoped TTL and LRU cache | [e71cf8525](https://github.com/fjellgrunn/python-cache/commit/e71cf8525f33515cd9d2fef7864176678455f733) | [CI](https://github.com/fjellgrunn/python-cache/actions) |
| [python-graph-api](https://github.com/fjellgrunn/python-graph-api) | Bounded graph projections | [e76f81feb](https://github.com/fjellgrunn/python-graph-api/commit/e76f81feb8be8f5643b2227861fafd69dee9735c) | [CI](https://github.com/fjellgrunn/python-graph-api/actions) |

## Update one component

1. Start in the component repository. Add a regression and run its local and isolated tests. Check the agent instructions and the documented storage or API boundary.
2. Starting at the changed dependency, update all consumers in dependency order. Use a reviewed commit for each direct dependency. Check for duplicate type definitions. A shared interface must have one identity throughout the installed graph.
3. Update this integration manifest, the revision table above and any lockfile together. Verify a clean checkout over HTTPS. Run this repository’s examples and integration tests with each supported optional backend.
4. If verification fails, restore the previous manifest, revision table and lockfile together. Keep customer stores untouched throughout the rehearsal.

Review the [language comparison](https://getfjell.com/languages.html) and [component map](https://getfjell.com/architecture.html).
