#!/usr/bin/env bash
# Scrape trending history from the Wayback Machine and build the web page.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python "$ROOT/tools/trending/scrape.py" "$@"
python "$ROOT/tools/trending/build_web.py"
