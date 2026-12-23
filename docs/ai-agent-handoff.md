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

Pinned reusable workflows: `commondevops` v6.31.0, `containerdevops` 6.26.0, `pydevops` 4.0.3.

Jobs and where they run:

- `ci.yml`: `python-quality` with `vulture_deptry_gate` and `hypothesis_profile: ci`.
- `ops.yml`: docs, `common-policy`, `common-migration`, pins, scaffold, threshold drift, suppressions.
  The migration job upgrades a database seeded with rows from the last tag, then replays the new
  migrations down and up. Its steps are `scripts/migration-step.sh`; the rows come from
  `api/scripts/migration_rows.py`, which reads the schema, so a new table needs no change.
- `images.yml`: lint, build, scan, Compose smoke with header checks, `common-image-guard`, and `required`.
  `release.yml` calls it on a tag, so one run publishes and signs the image and writes the digests
  into the release. The `release: published` trigger is not used.
- `release.yml`: `common-version-preflight` first (`pyproject.toml`, `__init__.py`, `openapi.json`,
  and the changelog heading must equal the tag). Change the version in all four.
- `mutation-python.yml`: weekly, one job per package, floor from the guardrails profile.

The local gate runs `scripts/run-ops-local.sh` for `ops.yml` and `release.yml`, and prints
`skipped: <job> (reason)` for each job that only GitHub can run.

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
- The OpenAPI comparison and the migration check run from the pinned `commondevops`. The local gate
  fetches that commit into `.cache/commondevops`.
- The image build passes `dockle_accept_files: settings.py`: dockle reads `skadi/settings.py` as a
  credential file. It holds setting names only.
- The mutation run has about 5,500 mutants, and a survivor runs every test that reaches it
  (about 50 s). Run one package by hand: `cd api && uv run mutmut run 'skadi.tokens.*'`. A first
  hosted run shows whether 240 minutes per package is enough.
- The local gate runs the tools of `api/uv.lock`; CI runs the ci-python image, whose versions can differ.

## Recent history

- Wave 1 started on 2026-12-19 and ends with 1.0.0.

*Last updated: 2026-12-23.*
