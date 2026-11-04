#!/usr/bin/env bash
# STK launch kit — VPS-B match day CS2
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT"
if [[ ! -f scripts/cs2-up.sh ]]; then
  echo "Missing scripts/cs2-up.sh" >&2
  exit 1
fi
exec ./scripts/cs2-up.sh
