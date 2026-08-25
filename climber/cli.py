"""Command-line entry point for huggingface-climber."""

import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

from climber import __version__

# Map sub-project names to the Python scripts that implement each pipeline.
# Each entry is (script_path_under_repo_root, extra_argv).
PIPELINES = {
    "embodied": [
        ("tools/embodied/optimal_pipeline.py", []),
    ],
    "pku": [
        ("tools/pku/pku_final.py", []),
    ],
    "trending": [
        ("tools/trending/scrape.py", ["--days", "30"]),
        ("tools/trending/build_web.py", []),
    ],
}

# Generated HTML pages per sub-project, opened by `climber demo`.
# All pages are self-contained (data is inlined at build time), so they
# can be opened directly via file:// URIs without a local server.
DEMO_PAGES = {
    "embodied": [
        "outputs/embodied/leaderboard.html",
        "outputs/embodied/projects.html",
    ],
    "pku": [
        "outputs/pku/pku_network.html",
    ],
    "trending": [
        "outputs/trending/index.html",
    ],
}


def _repo_root() -> str:
    # cli.py lives in climber/ under the repo root.
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run_script(root: str, script: str, extra_args: list[str]) -> int:
    path = os.path.join(root, script)
    cmd = [sys.executable, path] + extra_args
    # Keep CLI output pure ASCII: non-ASCII symbols crash on GBK pipes (Windows).
    print("\n> " + " ".join(cmd))
    return subprocess.run(cmd, cwd=root, check=False).returncode


def _cmd_run(args: argparse.Namespace) -> int:
    root = _repo_root()
    targets = list(PIPELINES.keys()) if args.target == "all" else [args.target]
    scripts = []
    for target in targets:
        scripts.extend(PIPELINES[target])
    for script, extra_args in scripts:
        rc = _run_script(root, script, extra_args)
        if rc != 0:
            print(f"\n[fail] {script} exited with code {rc}", file=sys.stderr)
            return rc
    print("\n[ok] pipeline complete")
    print("-> view the results in your browser with `climber demo`")
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    """Open the generated HTML results in the default browser."""
    root = _repo_root()
    targets = list(DEMO_PAGES.keys()) if args.target == "all" else [args.target]
    pages = [page for target in targets for page in DEMO_PAGES[target]]
    opened = 0
    for page in pages:
        path = os.path.join(root, page)
        if not os.path.exists(path):
            print(f"[missing] {page} -- run `climber run` first to generate it", file=sys.stderr)
            continue
        uri = Path(path).resolve().as_uri()
        print(f"> open {page}")
        if webbrowser.open(uri):
            opened += 1
        else:
            print(f"[fail] could not launch a browser for {page}", file=sys.stderr)
    if opened == 0:
        print("No pages were opened.", file=sys.stderr)
        return 1
    print(f"\n[ok] opened {opened} page(s) in your browser")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="climber",
        description="Mining the Hugging Face ecosystem: embodied-AI leaderboard, "
        "trending history, and follow-network analysis.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command", title="commands")

    run_parser = subparsers.add_parser("run", help="run a workflow pipeline")
    run_parser.add_argument(
        "target",
        choices=["embodied", "pku", "trending", "all"],
        help="which pipeline to run (all runs embodied, pku, and trending in order)",
    )
    run_parser.set_defaults(func=_cmd_run)

    demo_parser = subparsers.add_parser(
        "demo", help="open the generated HTML results in your browser"
    )
    demo_parser.add_argument(
        "target",
        nargs="?",
        default="all",
        choices=["embodied", "pku", "trending", "all"],
        help="which results to open (default: all)",
    )
    demo_parser.set_defaults(func=_cmd_demo)

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
