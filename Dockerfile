# Twiggy Genie production container (FastAPI + authenticated FastMCP)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    PORT=8000 \
    MCP_HOST=127.0.0.1 \
    MCP_PORT=8001 \
    ENVIRONMENT=production \
    ENABLE_EVAL_ENDPOINT=false

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-emit-project -o /tmp/requirements.txt \
    && uv pip install --system --no-cache -r /tmp/requirements.txt psycopg[binary] \
    && rm -f /tmp/requirements.txt

COPY app ./app
COPY mcp_server ./mcp_server
COPY data ./data
COPY main.py ./main.py
COPY scripts/start_production.py ./scripts/start_production.py

EXPOSE 8000

CMD ["python", "scripts/start_production.py"]
