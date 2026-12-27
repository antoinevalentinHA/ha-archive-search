#!/usr/bin/env bash
# Starts docker-compose.auth.yml and checks that nothing answers without the
# password. Uses the local image, demo data and a throwaway password.
set -euo pipefail
cd "$(dirname "$0")"
work="$(mktemp -d)"
export HSA_VERSIONS="$work/versions" HSA_USERS_FILE="$work/users" HSA_PORT=18099
HSA_UID="$(id -u)"; HSA_GID="$(id -g)"; export HSA_UID HSA_GID
compose() { docker compose -p search-auth-test -f docker-compose.auth.yml "$@"; }
trap 'compose logs || true; compose down -v; rm -rf "$work"' EXIT

mkdir -p "$HSA_VERSIONS/2026-12-01_04-45_demo"
echo "entity_id: light.kitchen" > "$HSA_VERSIONS/2026-12-01_04-45_demo/configuration.yaml"
echo "me $(docker run --rm caddy:2 caddy hash-password --plaintext demo-password)" > "$HSA_USERS_FILE"
chmod 644 "$HSA_USERS_FILE"
compose up -d

url=http://127.0.0.1:18099
status() { curl -s -o /dev/null -w '%{http_code}' "$@" || true; }
expect() { [ "$1" = "$2" ] || { echo "FAILED: $3: got $1, expected $2"; exit 1; }; echo "ok: $3"; }

for _ in $(seq 30); do [ "$(status -u me:demo-password $url/health)" = 200 ] && break; sleep 1; done
expect "$(status -u me:demo-password $url/health)" 200 "the password opens"
for path in / /health /search /export /anything; do
  expect "$(status "$url$path")" 401 "$path asks for the password"
done
expect "$(status -u me:wrong $url/)" 401 "a wrong password is refused"
expect "$(status -d query=light.kitchen $url/export)" 401 "no export without the password"
found="$(curl -sf -u me:demo-password -d query=light.kitchen -d format=jsonl $url/export)"
[[ "$found" == *'"match_count":1'* ]] || { echo "FAILED: search"; exit 1; }
echo "ok: search"
expect "$(docker port ha_archive_search_web)" "" "the application publishes no port"

# Without a user, everything must stay closed.
: > "$HSA_USERS_FILE"
compose restart proxy > /dev/null
sleep 3
code="$(status $url/health)"
[ "$code" != 200 ] || { echo "FAILED: open without any user"; exit 1; }
echo "ok: closed without any user ($code)"
