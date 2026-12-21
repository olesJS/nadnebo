#!/usr/bin/env bash
# Public HTTPS URL for the local production stack via a Cloudflare Quick Tunnel
# (no account, no domain). The URL changes on every run. Stop with Ctrl+C.
set -euo pipefail

CLOUDFLARED="${CLOUDFLARED:-cloudflared}"
LOCAL_URL="http://localhost:8080"

if ! command -v "$CLOUDFLARED" >/dev/null 2>&1; then
  cat <<'MSG'
cloudflared is not installed. On macOS (Intel) without Homebrew:

  curl -L -o /tmp/cloudflared.tgz \
    https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-amd64.tgz
  tar -xzf /tmp/cloudflared.tgz -C /tmp
  sudo mv /tmp/cloudflared /usr/local/bin/cloudflared
  cloudflared --version

Then run `make tunnel` again.
MSG
  exit 1
fi

if ! curl -sf -o /dev/null "$LOCAL_URL/api/v1/health"; then
  echo "Nothing answers at $LOCAL_URL. Start the production stack first: make prod-up"
  exit 1
fi

echo "Starting a Quick Tunnel to $LOCAL_URL (Ctrl+C to stop)..."
"$CLOUDFLARED" tunnel --no-autoupdate --url "$LOCAL_URL" 2>&1 | while IFS= read -r line; do
  echo "$line"
  if [[ "$line" =~ (https://[a-z0-9-]+\.trycloudflare\.com) ]]; then
    printf '\n  Public URL: %s\n\n' "${BASH_REMATCH[1]}"
  fi
done
