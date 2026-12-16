#!/usr/bin/env python3
"""Batch WebP to PNG converter (thin executable entry point).

The implementation lives in the ``webp2png`` package. Examples:
    python webp_to_png_batch.py "C:/images" -o "C:/converted" -r
    python webp_to_png_batch.py "C:/images/photo.webp" --overwrite
"""

from webp2png import __version__
from webp2png.cli import main

__all__ = ["__version__", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
