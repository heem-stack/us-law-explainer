FROM python:3.12-slim

WORKDIR /app

# psycopg[binary] ships its own libpq, so no system Postgres client libs
# are needed here.
COPY pyproject.toml ./
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
COPY scripts ./scripts

RUN pip install --no-cache-dir .

EXPOSE 8000

# Run pending migrations, then start the API. A managed-Postgres provider
# (see DEPLOYMENT.md) is expected to already have the pgvector extension
# available for `CREATE EXTENSION vector` in migration 0001 to succeed.
# No access log: it would keep what people searched for (see the site's
# privacy notice).
# `exec` hands the stop signal to the API, so it finishes the searches under way.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log"]
