# Outputs

Showcase deliverables produced by the pipelines. The directory is mostly excluded from
version control; only the latest curated showcase files are tracked.

## Tracked showcase files

- `embodied/` - `leaderboard.html`, `projects.html`, `optimal_top10.json` (latest run)
- `pku/` - latest final report, top10/top30 lists, and `pku_network.html` network visualization
- `trending/` - `index.html` trending history page

## Rebuild

| Output | Command |
|---|---|
| embodied leaderboard & pages | `python tools/embodied/optimal_pipeline.py` then `python tools/embodied/make_leaderboard.py` / `make_projects_page.py` |
| pku reports & network | `python tools/pku/pku_final.py` then `python tools/pku/build_html.py` |
| trending page | `python tools/trending/build_web.py` |
