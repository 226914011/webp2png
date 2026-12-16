"""Allow ``python -m webp2png``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
