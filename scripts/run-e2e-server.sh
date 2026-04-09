#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_NAME="kanban-studio-e2e"
CONTAINER_NAME="kanban-studio-e2e"
PORT="${PLAYWRIGHT_PORT:-3000}"
ENV_FILE="${ROOT_DIR}/.env"

cleanup() {
  docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
}

trap cleanup EXIT

cleanup
docker build -t "${IMAGE_NAME}" "${ROOT_DIR}"

docker_args=(
  --name "${CONTAINER_NAME}"
  -p "${PORT}:8000"
)

if [ -f "${ENV_FILE}" ]; then
  docker_args+=(--env-file "${ENV_FILE}")
fi

docker run "${docker_args[@]}" "${IMAGE_NAME}"
