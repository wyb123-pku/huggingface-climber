#!/usr/bin/env bash
# Run the pku pipeline (fetch network -> verified ranking -> render).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python "$ROOT/tools/pku/pku_final.py" "$@"
