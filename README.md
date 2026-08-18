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

After `pip install -e .`:

```bash
climber run embodied     # generate outputs/embodied/optimal_top10.json
climber run pku          # generate outputs/pku/*.md
climber run trending     # fetch 30 days of Wayback snapshots + build outputs/trending/index.html
climber run all          # run the three pipelines in order
```

You can still call the underlying scripts directly (useful for non-editable installs or custom flags):

```bash
python tools/embodied/optimal_pipeline.py
python tools/trending/scrape.py --days 30
python tools/trending/build_web.py
python tools/pku/pku_final.py
```

## Preview

| embodied | pku | trending |
|---|---|---|
| ![embodied top10](assets/preview_embodied.png) | ![pku network](assets/preview_pku.png) | ![trending history](assets/preview_trending.png) |
| `outputs/embodied/leaderboard.html` | `outputs/pku/pku_network.html` | `outputs/trending/index.html` |

## Repository layout

```
climber/        reusable Python package (CLI)
tools/          workflow entry points per sub-project (embodied / pku / trending)
data/           human-curated datasets (tracked) — generated data is gitignored
outputs/        showcase deliverables (latest run tracked)
docs/           analysis reports from the original research
third-party/    vendored external code (d3.v7)
tests/          unit tests
```

## Documentation

- **Embodied project**
  - Full project record (six iteration rounds): [docs/embodied_project_record.md](docs/embodied_project_record.md)
  - Process report & root-cause/coverage analysis: [docs/process_report.md](docs/process_report.md), [docs/root_cause_analysis.md](docs/root_cause_analysis.md), [docs/coverage_analysis.md](docs/coverage_analysis.md)
- **PKU members project**
  - Full project record (search strategy evolution): [docs/pku_project_record.md](docs/pku_project_record.md)
  - P1→P2 co-design notes: [docs/pku_design.md](docs/pku_design.md)

## License

[MIT](LICENSE)
