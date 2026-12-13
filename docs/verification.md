# Foundation verification — 13 December 2026

| Check | Evidence | Result |
|---|---|---|
| Python source syntax | Python 3.12.10 compileall over src, tests, scripts and migrations | Passed |
| Credentials helper | Ran twice and compared the local configuration hash after the second run | Passed; existing credentials preserved |
| Compose model | Docker Compose 5.5.1 validated the test profile with config -q | Passed |
| Native database smoke test | Started a temporary password-protected PostgreSQL 18 instance on loopback. Applied the bootstrap SQL, created a stand-in revision table, executed the SQL emitted by the upgrade and downgrade functions, then stopped the instance. | Passed for SQL only |
| Python environment | Created a 3.12 virtual environment. pip failed to resolve the package index hostname while installing build dependencies. | Dependencies and pytest execution unverified |
| Local Compose deployment | Developer PowerShell transcript shows healthy database and API containers. The published readiness endpoint returned ready at revision 0001. | Passed |
| Container integration tests | After moving the pytest cache to /tmp/pytest-cache, the developer rebuilt the test image and reran the suite against the healthy API. | 5 passed in 0.50 seconds. No warnings reported. |
| Alembic replay | Developer invoked upgrade head again. The transcript shows container creation and no reported migration error. | Exit code unrecorded. Hosted CI checks replay and restart with the existing volume. |
| Publication | Git could not create .git in this workspace. GitHub CLI was unavailable. | Public repository and Actions execution pending |

## Acceptance procedure

On a machine with a working Docker Linux engine, follow README steps 1–5 from a clean checkout and a fresh project volume. For isolation, set COMPOSE_PROJECT_NAME to a new name before starting. Confirm all tests pass, repeat the upgrade, restart the stack using the existing volume and confirm readiness still reports revision 0001. Push the reviewed foundation to the intended GitHub account and retain the successful Actions run URL with the commit SHA. These are the remaining Phase 1 gates.
