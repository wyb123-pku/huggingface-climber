"""Allow running the package with `python -m climber`."""

import sys

from climber.cli import main

if __name__ == "__main__":
    sys.exit(main())
