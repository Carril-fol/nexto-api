FROM python:3.13-alpine AS builder

COPY --from=ghcr.io/astral-sh/uv:0.11.23 /uv /uvx /bin/

WORKDIR /nexto-api

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-install-project --no-dev


FROM python:3.13-alpine AS final

WORKDIR /nexto-api

RUN adduser -D -H -u 10001 nexto

COPY --from=builder --chown=nexto:nexto /nexto-api/.venv ./.venv
COPY --chown=orbit:orbit src/ ./src/
COPY --chown=orbit:orbit alembic/ ./alembic/
COPY --chown=orbit:orbit alembic.ini main.py ./

ENV PATH="/nexto-api/.venv/bin:$PATH"
ENV PYTHONPATH="/nexto-api/app"
ENV PYTHONUNBUFFERED=1
ENV FORWARDED_ALLOW_IPS="*"

USER orbit

EXPOSE nexto

CMD ["sh", "-c", "alembic upgrade head && exec python main.py"]