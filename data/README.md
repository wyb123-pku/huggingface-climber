# Data

This directory stores **human-curated datasets** that are essential to reproduce the results.
Generated data (snapshots, caches, SQLite databases) is intentionally excluded from version
control - see each tool's README for how to rebuild it.

## Curated files (tracked in git)

- `verification_results.json` - 205 manually verified records mapping Hugging Face members
  to organization affiliation (PKU project). Hand-curated; append-only.
- `pool.json` - manually maintained candidate pool of embodied-AI model repos
  (embodied project).

## Generated data (NOT tracked, rebuild via tools)

| File | Rebuild command |
|---|---|
| `snapshot.db` | `python tools/embodied/daily_snapshot.py` |
| `hf_trending.db` | `python tools/trending/scrape.py --days 30` |
| `pku_network.db` | `python tools/pku/fetch_network.py` |
