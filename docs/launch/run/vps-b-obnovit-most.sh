#!/bin/sh
# Reload the CS2 bridge between rounds. The game process stays up.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/../../.." && pwd)
cd "$ROOT"
export PYTHONPATH="$ROOT/tools${PYTHONPATH:+:$PYTHONPATH}"
python3 -m live_receive bridge-install
