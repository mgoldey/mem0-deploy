# Runtime dependencies are resolved by uv from uv.lock — no ad-hoc pip installs.
FROM python:3.12-slim

# Pinned uv binary (digest-pinned; update intentionally).
COPY --from=ghcr.io/astral-sh/uv@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb /uv /uvx /bin/

# Optional: if your network intercepts TLS, drop its CA at certs/corp-ca.crt
# and the build will trust it. The directory ships with .gitkeep, so this COPY
# works on a clean clone with no CA supplied.
COPY certs/ /usr/local/share/ca-certificates/
RUN update-ca-certificates

ENV UV_NATIVE_TLS=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first so edits to application code do not invalidate the layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY server/main.py /app/main.py

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
