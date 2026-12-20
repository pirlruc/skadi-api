# AI Agent Handoff

Living snapshot for the next agent. The backlog is [issues.yml](issues.yml). Guardrails are the
`docs/guardrails` submodule.

## Delivery status

| Item | Status |
|------|--------|
| `SKA-001` Bootstrap | Done |
| `SKA-002` Protocol | Done. [protocol/README.md](../protocol/README.md), schemas, and vectors |
| `SKA-003` Accounts and teams | Done. `api/src/skadi/auth/`, `api/src/skadi/teams/` |
| `SKA-004` Catalog | Done. `catalog/` copies sports-scraper every 15 minutes and reviews the full list daily |
| `SKA-005` Vault | Done. `vault/` stores ciphertext, public keys, and the signed log |
| `SKA-007` Season | Done. `season/`, with prices in cents |
| `SKA-006` Score and history | Done. `scoring/` gives parts from 0 to 1, and a client multiplies by weights. `history/` |
| `SKA-008` Social | Done. `social/`: votes, ratings, trips |
| `SKA-009` Notices | Done. `notices/`: app, mail, Web Push without content, calendar feed |
| `SKA-010` Results | Done. `results/`: matched rows only, names to look for, statistics |

## Commands / CI

`sh scripts/check-ci-local.sh` runs every gate. Only its last line, `check-ci-local passed`, means
success. The test database is on port 54331 (`api/docker-compose.test.yml`).

Pinned reusable workflows: `commondevops` v6.20.1, `containerdevops` 6.17.1, `pydevops` 3.11.4.

## Conventions

- One-line docstrings. Routes receive `Db` and `App` from `skadi/deps.py`.
- Errors are `ApiError(status, code, title)`. Clients use the code, people read the Portuguese title.
- Logs use an allow list in `skadi/logging.py`. Add a field only when it can never hold personal data.
- A team route takes `Member` or `Admin` from `skadi/teams/access.py`. Outsiders get 404.
  `tests/test_isolation.py` reads the OpenAPI file and calls every team route as an outsider.
- Work that can fail or wait is a job: add it to `HANDLERS` in `jobs/worker.py`.
- `uv run pytest -n 8` gives each process its own database and is four times faster.
- Run `scripts/export_openapi.py` after a route changes.
- A change that touches members or envelopes starts with `lock_team`. Log writes lock athletes in the
  order of their ids.
- Generate a migration in `api/` with `alembic revision --autogenerate --rev-id 000N`.
- Code that decrypts lives only in `api/tests/reference.py`. Never add it to the service.
- A released vector file never changes. A new format gets a new file.

## Known pitfalls

- The hosted typecheck, radon, and pylint runs include the tests, so a long test module can fail the
  maintainability gate. Split tests by subject.
- CI runs Gitleaks from `api/`, and Gitleaks reads its settings only from that folder. So
  `api/.gitleaks.toml` is a link to the file in the root.
- Every service in Compose needs a health check. The hosted Compose version refuses to wait for one
  without it, while 5.8 accepts it.
- BuildKit of Docker 28, which CI uses, gives a folder made by `COPY --chmod` the mode 0755. So the
  Dockerfile copies the folder above `/tmp`. Newer versions hide the mistake.
- `ops` checks read the private guardrails repository with the Actions secret `GUARDRAILS_READ_TOKEN`.
  Dependabot runs cannot see it, so they use the Dependabot secret `DEPENDABOT_GITHUB_TOKEN`.
- The repository needs access to the private CI images. It is set.
- The local gate uses the ports of a running stack. Set `WEB_PORT`, `API_PORT`, and `MAILPIT_PORT` to
  other values when one runs on the same computer.
- Compose takes the web app from its released image. To test an unreleased one, build it and set
  `SKADI_WEB_IMAGE`.
- The hosted OpenAPI comparison runs `openapi-diff.sh` and `fetch-verified.sh` from `scripts/`. They are
  copies from `commondevops`, and the local gate compares them with the pin.
- Mutation tests have no hosted workflow here yet.

## Recent history

- Wave 1 started on 2026-12-19 and ends with 1.0.0.

*Last updated: 2026-12-20.*
