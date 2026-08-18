"""Command-line entry point for climber."""

import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="climber",
        description="Mining the Hugging Face ecosystem: embodied-AI leaderboard, "
        "trending history, and follow-network analysis.",
    )
    parser.add_argument("--version", action="version", version=__import__("climber").__version__)
    parser.parse_args(argv)
    print("climber CLI - see tools/{embodied,pku,trending} for workflow entry points.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
