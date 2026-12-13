"""Entry point used by PyInstaller and for running from a source checkout."""

import sys

from clearcash.app import main

if __name__ == "__main__":
    sys.exit(main())
