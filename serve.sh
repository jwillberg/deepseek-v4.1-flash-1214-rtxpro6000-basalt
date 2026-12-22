#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# The v1.0.11 Compose profile uses --spec 8. Custom profiles can use 6 to
# disable tool-copy extension and its extra learning. Restore 6 with v1.0.10.
export HOST_UID=$(id -u) HOST_GID=$(id -g)
case "${1:-start}" in
  init)
    umask 077
    mkdir -p models secrets .build/cache
    if [[ ! -e secrets/api-key ]]; then
      (set -C; python3 -c 'import secrets; print(secrets.token_hex(32))' >secrets/api-key)
    fi
    if [[ ! -e .env ]]; then cp .env.example .env; fi
    ;;
  header) docker compose run --rm --no-deps -T --entrypoint .venv/bin/python \
    heabsy -c "$(cat scripts/header.py)" <reference.json ;;
  plan) python3 scripts/plan.py ;;
  start) docker compose config -q
    test -s secrets/api-key || { echo "Run ./serve.sh init first" >&2; exit 1; }
    docker compose up -d --wait --wait-timeout 900 ;;
  stop) docker compose down ;;
  logs) docker compose logs -f --tail 60 heabsy ;;
  status) docker compose ps ;;
  *) echo "Usage: $0 init|header|plan|start|status|logs|stop" >&2; exit 2 ;;
esac
