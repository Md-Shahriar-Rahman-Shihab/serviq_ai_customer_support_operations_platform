"""Module entrypoint for `python -m serviq`."""

from __future__ import annotations

from serviq.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
