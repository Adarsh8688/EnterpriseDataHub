# EnterpriseDataHub

A portfolio data platform for a simulated German manufacturer and distributor. The first business workflow reconciles sales and stock from separate operational systems. The foundation in this directory provides a PostgreSQL schema migration, a local FastAPI service, Compose and integration checks.

**Start here:** [product requirements, MVP and phase gates](docs/requirements.md) · [architecture, data flow and database grains](docs/architecture.md).

## Phase 1 development environment

Use Git, Docker Desktop with the Linux engine running (or Docker Engine on Linux), Docker Compose with support for service health conditions and `--wait`, and Python 3.12 for the credential helper. The API and test dependencies install inside the images. First build requires access to the Python package index and container registry. Run the following in the project directory.

1. Generate independent random local database credentials. The helper creates the ignored .env file once. On Windows use `py -3.12 scripts/configure.py`. On Linux use `python3.12 scripts/configure.py`.
2. Run `docker compose --profile test config -q` to validate interpolation and service dependencies.
3. Run `docker compose up --build --wait api` to initialise the named database volume, apply the migration and wait for API readiness.
4. Open [API documentation](http://127.0.0.1:58001/docs). GET /health should return alive. GET /ready should return ready and revision 0001. To choose another host port, set HUB_API_PORT in .env before startup. Use `docker compose port api 8000` to see the published address.
5. Run `docker compose --profile test run --build --rm tests` for the HTTP, database permissions and failure-path tests. Run `docker compose run --rm migrate alembic upgrade head` again to verify migration replay.
6. Run `docker compose down` when finished. The named database volume persists. Its initial credentials must match .env on restart.

For startup failures, use `docker compose ps -a` followed by `docker compose logs migrate` or `docker compose logs api`. An unavailable Linux-engine pipe means Docker Desktop must be running in Linux container mode. Keep .env private. This localhost foundation exposes only service health and OpenAPI. Authentication must land before business-data routes.

## Repository setup

Use the project folder as repository root and main as the default branch. From a Git-writable checkout run the following after reviewing the file list. The ignore rules exclude local secrets, environments and bundles.

```sh
git init -b main
git add .
git diff --cached --stat
git commit -m "feat: establish PostgreSQL and FastAPI foundation"
gh repo create EnterpriseDataHub --public --source=. --remote=origin --push
```

The last command requires GitHub CLI authenticated to the intended account with repository creation permission. The workflow at .github/workflows/foundation.yml builds the stack and runs the same integration tests on pushes and pull requests. Require its integration job before merging once the first run succeeds.

## Progress checklist

| Gate | State at handoff |
|---|---|
| Scope, MVP, acceptance criteria, fact grains and architectural decisions recorded | Written |
| FastAPI service, migration, credentials helper, test suite and CI workflow | Implemented |
| Python syntax, credential creation and Compose model validation | See verification record below |
| Local Compose startup, API readiness and live pytest | Healthy on port 58001 at revision 0001. Five tests passed in 0.50 seconds. |
| Migration replay and restart with the existing volume | Hosted workflow checks both. Successful run pending. |
| Public repository and passing hosted CI | Pending Git write access and GitHub publication |
| Phase 2 ingestion | Awaiting Phase 1 acceptance |

## Verification record

See [foundation checks and remaining evidence](docs/verification.md). Benchmark and business improvement claims will use measured results from reproducible fixtures. Portfolio metrics, dashboards and agents are scheduled deliverables.
