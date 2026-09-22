"""Run the ETL pipeline end-to-end: raw CSV -> validation -> database.

Usage:  python scripts/run_etl.py [--drop]
Reads DATABASE_URL from the environment (defaults to SQLite fallback).
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend.app.db.session import make_engine          # noqa: E402
from backend.app.models import ALL_MODELS, Base          # noqa: E402
from analytics.src.cleaning.etl import run_etl           # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--drop", action="store_true", help="drop existing tables first")
    args = parser.parse_args()

    engine = make_engine()
    if args.drop:
        Base.metadata.drop_all(engine)
        print("[ETL] existing tables dropped")
    Base.metadata.create_all(engine)
    print(f"[ETL] schema ready on {engine.url}")
    run_etl(engine)
    print("[ETL] done.")


if __name__ == "__main__":
    main()
