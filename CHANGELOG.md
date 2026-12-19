# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Service skeleton with health checks, problem documents, allow-listed logs, a Compose stack,
  and the local gate.
- Encryption protocol, version 1, with JSON schemas and known-answer vectors.
- Accounts with e-mail verification, password reset, and throttling. Browsers use a cookie and
  mobile clients use rotating tokens.
- Teams, invitations, and roles.
- A worker with a job queue that sends mail and deletes stale rows.
- A copy of the race calendar that reads only what changed, the news of each race, height profiles,
  and races that a team adds itself.
