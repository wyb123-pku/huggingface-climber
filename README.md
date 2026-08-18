# huggingface-climber

📊 Mining the Hugging Face ecosystem: embodied-AI leaderboard, trending history, and follow-network analysis.

Three tools, one methodology — crawl Hugging Face, score and filter with human-curated rules, snapshot into SQLite, and render static HTML pages:

| Sub-project | What it does | Entry points | Showcase |
|---|---|---|---|
| **embodied** | Top-10 leaderboard of embodied-AI models with daily snapshots | `tools/embodied/` | [leaderboard.html](outputs/embodied/leaderboard.html), [projects.html](outputs/embodied/projects.html) |
| **pku** | Top-10 PKU-affiliated HF members + follow-network analysis, backed by 205 hand-verified records | `tools/pku/` | [pku_network.html](outputs/pku/pku_network.html), [final report](outputs/pku/pku_final_report_20260818-1251.md) |
| **trending** | Reconstruction of historical HF trending lists via the Wayback Machine | `tools/trending/` | [index.html](outputs/trending/index.html) |

## Install

```bash
git clone https://github.com/wyb123-pku/huggingface-climber.git
cd huggingface-climber
pip install -e .
```

## Usage

```bash
# embodied: full pipeline
python tools/embodied/optimal_pipeline.py

# trending: backfill last 30 days from the Wayback Machine
python tools/trending/scrape.py --days 30
python tools/trending/build_web.py

# pku: network fetch + verified ranking
python tools/pku/fetch_network.py
python tools/pku/pku_final.py
python tools/pku/build_html.py
```

## Repository layout

```
climber/        reusable Python package (CLI)
tools/          workflow entry points per sub-project (embodied / pku / trending)
configs/        versioned run configurations
data/           human-curated datasets (tracked) — generated data is gitignored
outputs/        showcase deliverables (latest run tracked)
docs/           analysis reports
third-party/    vendored external code (d3.v7)
tests/          unit tests
```

## Documentation

- Embodied project analysis: [docs/coverage_analysis.md](docs/coverage_analysis.md), [docs/root_cause_analysis.md](docs/root_cause_analysis.md), [docs/process_report.md](docs/process_report.md)

## License

[MIT](LICENSE)
