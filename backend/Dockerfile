# Korxon backend: FastAPI + uv
FROM ghcr.io/astral-sh/uv:0.9-python3.12-bookworm-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Avval faqat bog'liqliklar — kod o'zgarganda bu qatlam keshdan olinadi
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY . .


FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --system korxon && useradd --system --gid korxon --home /app korxon

WORKDIR /app
COPY --from=builder --chown=korxon:korxon /app /app
# Biriktirilgan fayllar uchun (docker-compose'da volume ulanadi)
RUN mkdir -p /app/storage && chown korxon:korxon /app/storage

USER korxon
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
