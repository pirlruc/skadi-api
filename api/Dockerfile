# syntax=docker/dockerfile:1

FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv
WORKDIR /src
COPY pyproject.toml uv.lock README.md ./
COPY src src
COPY alembic alembic
COPY alembic.ini ./
RUN uv sync --frozen --no-dev --no-cache

FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e AS runtime
RUN apk upgrade --no-cache \
    && apk add --no-cache tzdata=2026f-r0 \
    && rm -rf /usr/local/lib/python3.13/ensurepip /usr/local/lib/python3.13/site-packages/pip* \
    && adduser -D -u 10001 app \
    && mkdir -p /empty/tmp \
    && chmod 1777 /empty/tmp
COPY --from=build /src/.venv /opt/skadi/.venv
COPY --from=build /src/src /opt/skadi/src
COPY --from=build /src/alembic /opt/skadi/alembic
COPY --from=build /src/alembic.ini /opt/skadi/alembic.ini

FROM scratch
LABEL org.opencontainers.image.title="skadi-api" \
      org.opencontainers.image.source="https://github.com/pirlruc/skadi-api" \
      org.opencontainers.image.licenses="GPL-3.0-only"
COPY --from=runtime /lib /lib
COPY --from=runtime /usr/lib /usr/lib
COPY --from=runtime /usr/local /usr/local
COPY --from=runtime /usr/share/zoneinfo /usr/share/zoneinfo
COPY --from=runtime /etc/ssl /etc/ssl
COPY --from=runtime /etc/passwd /etc/passwd
COPY --from=runtime /etc/group /etc/group
COPY --from=runtime /opt/skadi /opt/skadi
# The folder above /tmp is copied, because older builders ignore --chmod for the target itself.
COPY --from=runtime /empty/ /
ENV PATH=/opt/skadi/.venv/bin:/usr/local/bin:/usr/bin:/bin \
    PYTHONPATH=/opt/skadi/src \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/skadi
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "--factory", "skadi.main:build", "--no-access-log", "--host", "0.0.0.0", "--port", "8000"]
