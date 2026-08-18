#!/usr/bin/env bash
# Run the full embodied pipeline (crawl -> score -> render).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python "$ROOT/tools/embodied/optimal_pipeline.py" "$@"
