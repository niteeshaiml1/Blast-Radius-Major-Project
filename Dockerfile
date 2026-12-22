# Blast Radius in Docker (optional; `pip install -e .` is simpler on your own computer).
# Build the dashboard first, then a small Python image.
FROM node:22-slim AS ui
WORKDIR /app
COPY ui/package.json ui/package-lock.json ui/
RUN cd ui && npm ci
COPY ui ui
RUN mkdir -p src/blast_radius/server && cd ui && npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src src
COPY --from=ui /app/src/blast_radius/server/static src/blast_radius/server/static
RUN pip install --no-cache-dir . && git config --system --add safe.directory '*'
ENV BLAST_DATA_DIR=/data
VOLUME ["/data"]
EXPOSE 8765
# Your code is mounted at /work (see docker-compose.yml); open it in the dashboard as /work.
CMD ["blast", "serve", "--host", "0.0.0.0", "--no-browser"]
