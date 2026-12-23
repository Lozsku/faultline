# Two images from one file. Nothing is mounted from this folder, so it works on any Docker setup.
FROM postgres:17-alpine AS db
COPY shop/schema.sql /docker-entrypoint-initdb.d/

FROM python:3.12-slim AS shop
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH"
COPY shop shop
COPY bench bench
COPY detect.py .
