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
| `SKA-011` Review fixes of 1.0.0 | Done in 1.1.0 |
| `SKA-012` Merged races | Done in 1.1.0. `catalog/merge*.py` |
| `SKA-013` Protocol 1.1 | T1 done in 1.1.0. T2 (the API publishes the audit-key handover) is open |
| `SKA-014` Feed resume cursor | Open |
| `SKA-015` Dependabot git registry | Open |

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

- `ops.yml` also calls `common-tenant-outsider` (APP-TENANT-002). `scripts/tenant-start.sh` starts the
  stack and `api/scripts/tenant_seed.py` writes `.cache/tenant-seeds.json` through the public routes.
  Open and unproven routes, each with a reason, are the inputs of the job in `ops.yml`; the local gate
  runs the job through `scripts/run-ops-local.sh` and then frees ports 8010 and 8025. A new route needs a seed or a reason. Cases that need two identities in one
  request are in `tests/test_isolation.py`.
- Backup: `scripts/backup.sh DIR` and `scripts/restore.sh DIR` (`RESTORE_DB=name` restores into a scratch
  database). `scripts/check-backup-restore.sh` fails when a store of Compose is not in them.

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
- Lock order (K6): `lock_team`, races (a merge only), athletes by id (`lock_athlete`, `lock_athletes`),
  the envelopes of each athlete (`lock_envelopes`), then data requests. `tests/locks.py` records the
  statements, and `tests/test_lock_order.py` fails on a request that breaks the order.
- A list that can grow takes `Paging` from `skadi/paging.py`: `limit` 1 to 500 and an opaque `cursor`.
- Test helpers are top-level modules (`from kit import ...`), never named like a stdlib or installed
  module. `tests/` is not a package.
- Never add an inline suppression comment for ruff, pylint, or mypy. Reshape the code (a `BeforeValidator`
  function instead of a decorated method, for example, keeps vulture quiet).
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
- dockle reads a module named `settings.py` as a credential file, so the settings module is `skadi/config.py`. Do not
  add `dockle_accept_files`.
- The mutation run has about 5,500 mutants, and a survivor runs every test that reaches it
  (about 50 s). Run one package by hand: `cd api && uv run mutmut run 'skadi.tokens.*'`. A first
  hosted run shows whether 240 minutes per package is enough.
- mutmut runs the tests from a copy in `api/mutants/`. A test that reads a file next to it needs that file in `[tool.mutmut] also_copy`, or every shard fails at the first run (openapi.json, then the Dockerfile, on 2026-12-23; SKA-016). A local run leaves `api/mutants/`, which mypy then reads as a duplicate module: delete it before the gate.
- Docker on the development machine (2026-12-23): Docker Desktop for Linux stops the engine whenever its window process crashes, which happened six times in one day. The host engine (`DOCKER_CONTEXT=default`) is stable, but its containers resolve names through the home router and the Trivy container of the pinned containerdevops script cannot download its database. Until containerdevops#384 lands (SKA-016-T2), set `"dns"` in `/etc/docker/daemon.json` or use Docker Desktop.
- The local gate runs the tools of `api/uv.lock`; CI runs the ci-python image, whose versions can differ.

- The smoke file puts `web` behind a profile, so the gate no longer calls the web app.
- Docker Desktop can stop its daemon during a long run. Wait about 40 seconds and bring the test
  database back with `docker compose -f api/docker-compose.test.yml up --wait -d`.
- Protocol 1.1 lives in `protocol/README.md` section 7 and `api/tests/vectors_1_1.py`. Regenerate the
  file with `cd api && PYTHONPATH=tests uv run python tests/vectors_1_1.py`. The handover of the audit
  key (7.8) is specified, and the API does not publish it yet (SKA-013-T2).
- Dependabot cannot clone the private submodules: no updates entry attaches a git registry, so security updates fail with "Cloning of submodule failed" (`SKA-015`). Until then, fix an advisory by hand.
- The catalog sync reads the scraper feed by time, minus a one hour overlap. The scraper (1.6.0 and later) stamps changes at commit and returns a `resume_cursor`; using it is `SKA-014`.
- The Compose subnet `172.29.58.0/24` is pinned, so only one stack per Compose file can run on a machine: the tenant-outsider job of the gate fails with "Pool overlaps with other one" while a local stack is up. Take that stack down (volumes stay) before the gate until `SKA-014-T2`.
- Behind a proxy, set `TRUSTED_PROXY_NETWORKS`. Compose pins the subnet `172.29.58.0/24`; the web app
  has `172.29.58.10`.

## Recent history

- Wave 1 started on 2026-12-19 and ends with 1.0.0.
- Wave 2 (2026-12-23): PR #35 moved to guardrails 1.23.0 and the shared ops workflows. PR #50 fixed the
  review findings (lock order, merged races, paging, hash bound, trusted proxies, backups, tenant
  outsider job) and published protocol 1.1. Released as 1.1.0. The tag push publishes the image.
- Wave close: `SKA-014` (resume cursor) and `SKA-015` (Dependabot git registry) added to the backlog.

*Last updated: 2026-12-23 — SKA-016: the Dockerfile copy for mutmut waits on a local gate that Docker on this machine cannot finish yet.*
