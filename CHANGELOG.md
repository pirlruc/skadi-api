# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.1.0] - 2026-12-23

### Added

- Protocol 1.1, trust in keys: section 7 of `protocol/README.md` and `protocol/vectors/v1.1.json`.
  Clients compare user-key fingerprints, check an opened team key against the listed one, keep a
  rollback rule for vault backups, and check the address and expiry of an envelope before decrypting.
  Version 1 and `v1.json` do not change.
- The audit action `merged` and the notice `race_merged`: when the calendar merges two events of one
  race, team data (selection, votes, ratings, enrollments, trips, results, envelopes) moves to the
  surviving race, and the people of the team get a notice.
- `limit` and `cursor` on the race list (answer in `X-Next-Cursor`) and on the ranking and its
  preview (`next_cursor`). A request without them gets up to 500 rows, as before.
- Errors `413 too_large` (a body over 4 MiB), `503 busy` with `Retry-After` (every password hash slot
  is in use), and `500 internal_error`, which logs only the exception type.
- Settings `TRUSTED_PROXY_NETWORKS`, `PASSWORD_HASH_SLOTS`, `PASSWORD_HASH_WAIT_SECONDS`, and
  `CATALOG_SYNC`.
- `scripts/backup.sh`, `scripts/restore.sh`, and `scripts/check-backup-restore.sh`: the database, the
  volume, and the secrets file, restored in the local gate into a scratch database.
- A `tenant-outsider` job in `ops.yml` (APP-TENANT-002) with `api/scripts/tenant_seed.py`, and tests of
  paths that mix two teams, athletes on admin routes, and the sessions, envelopes, and questions of
  another account.

- A migration check in CI: a database with rows from the last release is upgraded, and the new
  migrations replay down and up.
- A weekly mutation workflow with one job per package.
- `vulture` and `deptry` gates, a derandomized Hypothesis profile, and the reporting contact and
  disclosure timeline in `SECURITY.md`.

### Changed

- Every route that changes members, envelopes, or data requests takes its locks in one order: team,
  races, athletes by id, envelopes, then requests. Two requests can no longer deadlock.
- Asking again after a team key retires updates the open request instead of failing with a conflict.
- A job whose lease expired six times is marked dead. A calendar cursor that repeats stops the read.
- A race that the scraper drops from a stage closes its sharing (K7).
- Times in request bodies must carry a time zone.
- Password hashing runs with explicit Argon2id parameters (3 passes, 64 MiB, 4 lanes) in a bounded pool.
- A login is limited per address and e-mail pair (20 per hour). The proxy count `TRUSTED_PROXIES` is
  deprecated for the list of networks; Compose pins its subnet and the address of the web app.
- A calendar review that would withdraw more than half of the copied races is skipped and logged.
- The scheduler can be turned off with `CATALOG_SYNC=false`, as the Compose smoke run does.
- Phone sessions end after 180 days. `SMTP_USER` needs `SMTP_TLS=true`. Push delivery connects to the
  address it checked and reads only the status, and a failed subscription no longer stops the others.
- The API image does not write access logs. Migrations set `lock_timeout`, and `citext` is pinned.
- Reusable workflows moved to commondevops v6.31.0, containerdevops 6.26.0, and pydevops 4.0.3;
  guardrails and the scaffold to 1.23.0.
- The license deny lists add the licenses that cannot join a GPL-3.0-only work.
- A tag push publishes the signed image and writes the digests in the same run.
- `ops.yml` calls `common-policy`, and the OpenAPI check runs from the pinned script.
- The local gate names each job that only GitHub can run.

### Removed

- The copies of `openapi-diff.sh` and `fetch-verified.sh`, and the `api/.gitleaks.toml` link.

## [1.0.0] - 2026-12-20

### Added

- The Compose file also starts the web app, so one command runs the whole product.
- The protocol names every field of the vault content, for clients that share a vault backup.

### Changed

- Compose trusts one proxy by default, which is the web app. Set `TRUSTED_PROXIES=2` behind another.

## [0.1.0] - 2026-12-19

### Added

- Service skeleton with health checks, problem documents, allow-listed logs, a Compose stack,
  and the local gate.
- Encryption protocol, version 1, with JSON schemas and known-answer vectors.
- Accounts with e-mail verification, password reset, and throttling. Browsers use a cookie and
  mobile clients use rotating tokens.
- Teams, invitations, and roles.
- A worker with a job queue that sends mail and deletes stale rows, and its health check.
- A copy of the race calendar that reads only what changed, the news of each race, height profiles,
  and races that a team adds itself.
- A season per team: chosen races with deadlines and subsidies, sign-up, kept prices, shared costs,
  and a budget.
- Notices in the app, by mail, and by Web Push, with settings for each person, and a private calendar
  feed. No message holds personal data.
- Encrypted envelopes with personal data for one race. They are deleted when the athlete is enrolled,
  revokes them, or changes the distance, when they expire, and when an admin leaves. Each athlete has
  a signed log of every access.
- Votes, ratings for each edition, and shared cars and lodging.
- Import of past races since 2022, matched to race series with a queue for open questions.
- A score for every race with four presets, own criteria, a breakdown, and a penalty for close dates.
- Results that athletes enter or that a client matches, a question for unsure matches, and statistics
  of athletes, best times, and years. Rows of people outside the team are refused.
