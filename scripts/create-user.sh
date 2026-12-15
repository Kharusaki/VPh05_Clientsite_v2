#!/usr/bin/env bash
set -euo pipefail

# Создаёт/обновляет пользователя для локального Docker Registry (htpasswd).
# Использование:
#   ./scripts/create-user.sh <username> <password>
# Или через переменные окружения:
#   REGISTRY_USER=admin REGISTRY_PASSWORD=secret ./scripts/create-user.sh
#
# Скрипт использует контейнер httpd:2-alpine, поэтому htpasswd на хосте не нужен.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
AUTH_DIR="${PROJECT_DIR}/deploy/registry/auth"
HTPASSWD_FILE="${AUTH_DIR}/htpasswd"

USERNAME="${1:-${REGISTRY_USER:-}}"
PASSWORD="${2:-${REGISTRY_PASSWORD:-}}"

if [[ -z "${USERNAME}" || -z "${PASSWORD}" ]]; then
  echo "Usage: $0 <username> <password>" >&2
  echo "   or: REGISTRY_USER=... REGISTRY_PASSWORD=... $0" >&2
  exit 1
fi

mkdir -p "${AUTH_DIR}"

if [[ -f "${HTPASSWD_FILE}" ]]; then
  # Обновляем существующего пользователя / добавляем нового (-bB: batch, bcrypt)
  docker run --rm --entrypoint htpasswd -v "${AUTH_DIR}:/auth" httpd:2-alpine \
    -Bb /auth/htpasswd "${USERNAME}" "${PASSWORD}"
  echo "User '${USERNAME}' updated in ${HTPASSWD_FILE}"
else
  # Создаём файл и первого пользователя (-c: create)
  docker run --rm --entrypoint htpasswd -v "${AUTH_DIR}:/auth" httpd:2-alpine \
    -Bbc /auth/htpasswd "${USERNAME}" "${PASSWORD}"
  echo "User '${USERNAME}' created in ${HTPASSWD_FILE}"
fi

chmod 644 "${HTPASSWD_FILE}"
echo "Done. Registry auth file is ready."
