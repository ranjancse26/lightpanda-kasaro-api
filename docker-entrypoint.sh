#!/bin/sh
set -eu

: "${KASARO_PROXY_URL:?Set KASARO_PROXY_URL to your Kasaro HTTP proxy URL}"

echo "Starting Lightpanda CDP server..."

lightpanda serve \
  --host "${LIGHTPANDA_HOST:-127.0.0.1}" \
  --port "${LIGHTPANDA_PORT:-9222}" \
  --http-proxy "$KASARO_PROXY_URL" \
  --log-level "${LIGHTPANDA_LOG_LEVEL:-info}" &

LIGHTPANDA_PID=$!

cleanup() {
  echo "Stopping Lightpanda..."
  kill "$LIGHTPANDA_PID" 2>/dev/null || true
  wait "$LIGHTPANDA_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

ready=0
i=0
while [ "$i" -lt 45 ]; do
  if ! kill -0 "$LIGHTPANDA_PID" 2>/dev/null; then
    echo "Lightpanda exited before becoming ready."
    exit 1
  fi

  if curl -fsS "http://${LIGHTPANDA_HOST:-127.0.0.1}:${LIGHTPANDA_PORT:-9222}/json/version" >/dev/null; then
    ready=1
    break
  fi

  i=$((i + 1))
  sleep 1
done

if [ "$ready" -ne 1 ]; then
  echo "Timed out waiting for Lightpanda CDP."
  exit 1
fi

echo "Lightpanda is ready. Starting FastAPI..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
