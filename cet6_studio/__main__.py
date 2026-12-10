"""Allow running via `python3 -m cet6_studio`."""

import sys
from cet6_studio.cli import main

if __name__ == "__main__":
    sys.exit(main())
