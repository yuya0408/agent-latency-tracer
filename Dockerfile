# The MCP server's image for AgentCore Runtime, which runs linux/arm64
# containers and sends MCP requests to port 8000, path /mcp.
#   docker buildx build --platform linux/arm64 -t agent-latency-tracer/mcp-server .
FROM python:3.14-slim
# uv installs exactly the versions in uv.lock, so rebuilding the image does not
# change them. Python comes from this image, not from uv.
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1     UV_PYTHON_DOWNLOADS=never     PATH="/app/.venv/bin:$PATH"

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY system/ system/
COPY tracing/ tracing/
# rds: pgvector search (stage 5). aws: sending spans to CloudWatch.
RUN uv sync --locked --no-editable --no-cache --extra rds --extra aws
# RDS's CA certificates, for PGSSLMODE=verify-full.
ADD https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /app/rds-ca.pem

ENV MCP_SERVER_HOST=0.0.0.0 \
    TRACE_TO=cloudwatch
EXPOSE 8000
# Run as an unprivileged user, not root. Checked with local Docker; the runs
# on AgentCore Runtime used the earlier image, which ran as root.
RUN useradd --create-home app
USER app
CMD ["python", "-m", "system.mcp_server"]
