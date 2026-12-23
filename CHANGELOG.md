# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- A migration check in CI: a database with rows from the last release is upgraded, and the new
  migrations replay down and up.
- A weekly mutation workflow with one job per package.
- `vulture` and `deptry` gates, a derandomized Hypothesis profile, and the reporting contact and
  disclosure timeline in `SECURITY.md`.

### Changed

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
