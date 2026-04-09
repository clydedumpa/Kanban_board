#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_NAME="kanban-studio"
CONTAINER_NAME="kanban-studio-app"
PORT="8000"
ENV_FILE="${ROOT_DIR}/.env"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker is required but was not found on PATH."
  exit 1
fi

if docker ps -a --format '{{.Names}}' | grep -Eq "^${CONTAINER_NAME}\$"; then
  docker rm -f "${CONTAINER_NAME}" >/dev/null
fi

docker build -t "${IMAGE_NAME}" "${ROOT_DIR}"
docker_args=(
  -d
  --name "${CONTAINER_NAME}"
  -p "${PORT}:8000"
)

if [ -f "${ENV_FILE}" ]; then
  docker_args+=(--env-file "${ENV_FILE}")
fi

docker run "${docker_args[@]}" "${IMAGE_NAME}" >/dev/null

echo "Kanban Studio is starting on http://127.0.0.1:${PORT}"
