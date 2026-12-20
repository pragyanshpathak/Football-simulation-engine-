"""Allow `python -m viewer` as a shortcut for `python -m viewer.server`."""

from viewer.server import main

if __name__ == "__main__":
    raise SystemExit(main())
