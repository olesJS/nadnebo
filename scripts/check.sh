#!/usr/bin/env bash
# Stop hook: run checks only when there are uncommitted changes.
# Exit 2 sends Claude back to work with stderr as the reason. Exit 0 lets it stop.
set -u

cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/..}" || exit 0

changes="$(git status --porcelain 2>/dev/null)"
[ -z "$changes" ] && exit 0

fail=0
report=""

if echo "$changes" | grep -Eq '^.. "?backend/' && [ -f backend/pyproject.toml ]; then
  if ! docker info >/dev/null 2>&1; then
    echo "check.sh: Docker is not running, backend checks skipped. Start Docker Desktop."
  else
    out="$(make lint test 2>&1)"
    if [ $? -ne 0 ]; then
      fail=1
      report+=$'Backend checks failed (make lint test):\n'"$(echo "$out" | tail -n 60)"$'\n'
    fi
  fi
fi

if echo "$changes" | grep -Eq '^.. "?frontend/' && [ -d frontend/node_modules ]; then
  out="$(make fe-check 2>&1)"
  if [ $? -ne 0 ]; then
    fail=1
    report+=$'Frontend checks failed (make fe-check):\n'"$(echo "$out" | tail -n 60)"$'\n'
  fi
fi

if [ $fail -ne 0 ]; then
  echo "$report" >&2
  exit 2
fi
exit 0
