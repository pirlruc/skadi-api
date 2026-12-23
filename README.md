# skadi-api

API for running and trail running teams in Portugal. A team ranks races, plans a season, and enrolls
its athletes. The public race facts come from
[sports-scraper](https://github.com/pirlruc/sports-scraper).
[skadi-web](https://github.com/pirlruc/skadi-web) is the web client.

**Personal data:** names, identity numbers, and medical dates are encrypted on the athlete's device.
This service stores only ciphertext that it cannot open.

## Run it

You need Docker and the address of a sports-scraper API.

```sh
cp .env.example .env   # then set the secrets and SCRAPER_API_BASE_URL
docker compose up --wait --build
```

Open <http://127.0.0.1:5183>. The API is on port 8010. With `SKADI_API_IMAGE` set to a released image,
such as `ghcr.io/pirlruc/skadi-api:1.0.0`, leave out `--build`.

The example file starts a test mail server. Read its mail at <http://127.0.0.1:8025>.

Behind a real address, put an HTTPS proxy in front of the web port, set `PUBLIC_URL` and
`TRUSTED_PROXY_NETWORKS` (the web app and the network of your proxy), and remove
`COOKIE_SECURE=false`. Back up the database and `AUDIT_SECRET`.

| Variable | Meaning | Default |
|---|---|---|
| `POSTGRES_PASSWORD` | Database password | required |
| `SESSION_SECRET` | Keys the token digests. A new value signs everybody out | required |
| `AUDIT_SECRET` | Derives the key that signs the audit logs. Keep it forever: with a new value, old entries no longer verify | required |
| `SCRAPER_API_BASE_URL` | Address of sports-scraper, without `/api/v1` | required |
| `PUBLIC_URL` | Address people open. Links in mail use it | `http://127.0.0.1:5183` |
| `COOKIE_SECURE` | Send cookies only over HTTPS | `true` |
| `TRUSTED_PROXY_NETWORKS` | Networks (CIDR, comma-separated) of the proxies that may write `X-Forwarded-For`. A request from any other address counts as itself | the web app, `172.29.58.10/32`, in Compose |
| `TRUSTED_PROXIES` | Deprecated count of proxies, for the private networks. Use the list | `0` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | Mail server | host required, port `587` |
| `SMTP_TLS` | Use STARTTLS. Required when `SMTP_USER` is set | `true` |
| `PASSWORD_HASH_SLOTS` | Password hashes that may run at once, 64 MiB each. Without a value: a quarter of the memory, at most one per processor, 1 to 16 | derived |
| `PASSWORD_HASH_WAIT_SECONDS` | How long a request waits for a slot before `503 busy` | `2` |
| `CATALOG_SYNC` | With `false`, the scheduler does not read the calendar | `true` |
| `MAIL_FROM` | Sender of every mail | `Skadi <skadi@localhost>` |
| `REGISTRATION_OPEN` | With `false`, only an invited address can create an account | `true` |
| `SKADI_API_IMAGE`, `SKADI_WEB_IMAGE` | Images to run | a local build, and the released web app |
| `WEB_PORT`, `API_PORT`, `MAILPIT_PORT` | Local ports of the app, the API, and the test mail server | `5183`, `8010`, `8025` |

## Work on it

```sh
docker compose -f api/docker-compose.test.yml up --wait
cd api && uv sync && uv run pytest
uv run python scripts/export_openapi.py   # after a change to a route
cd .. && sh scripts/check-ci-local.sh     # every gate, before a push
```

The backlog is [docs/issues.yml](docs/issues.yml), and the notes for the next contributor are in
[docs/ai-agent-handoff.md](docs/ai-agent-handoff.md).

## License

GPL-3.0-only. See [LICENSE](LICENSE).
