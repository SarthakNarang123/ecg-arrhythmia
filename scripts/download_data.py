"""Download the MIT-BIH Arrhythmia Database (PhysioNet `mitdb`) into ``data/mitdb``.

The database is ~100 MB (48 half-hour two-lead records, 360 Hz, 11-bit) and is
redistributed by PhysioNet under the Open Data Commons Attribution License, so we
download it instead of committing it.

    Moody GB, Mark RG. "The impact of the MIT-BIH Arrhythmia Database."
    IEEE Eng in Med and Biol 20(3):45-50 (2001).
    Goldberger AL et al. "PhysioBank, PhysioToolkit, and PhysioNet."
    Circulation 101(23):e215-e220 (2000).

Usage:
    python scripts/download_data.py [--out data/mitdb]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import wfdb


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("data/mitdb"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    # dl_database skips files that already exist with the right size, so the
    # script is safe to re-run after an interrupted download.
    wfdb.dl_database("mitdb", dl_dir=str(args.out))
    n = len(list(args.out.glob("*.hea")))
    print(f"Downloaded {n} record headers into {args.out}")


if __name__ == "__main__":
    main()
