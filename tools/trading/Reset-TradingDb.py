# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Delete a trading database and create it again with the schema of Initialize-TradingDatabase.py (destructive).

The schema is not kept here: create_database and validate_database come from Initialize-TradingDatabase.py, so a reset database is exactly a newly
initialized one.  The migrations (Migrate-Trading*.py) run afterwards as for any new database.
"""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _initialize_module():
    spec = importlib.util.spec_from_file_location("initialize_trading_database", HERE / "Initialize-TradingDatabase.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def remove_database_files(db_path: Path) -> None:
    for path in (db_path, Path(str(db_path) + "-wal"), Path(str(db_path) + "-shm")):
        if path.exists():
            print(f"Deleting: {path}")
            path.unlink()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Delete and recreate a trading database (destructive)."
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        help="Database file to delete and recreate (required, no default)",
    )
    args = parser.parse_args(argv)
    if args.db_path is None:
        parser.error(
            "--db-path is required: this tool deletes the given database "
            "and has no default path"
        )
    db_path = args.db_path

    print()
    print("===============================================")
    print(" Trading DB v2 RESET")
    print("===============================================")
    print()
    print("WARNING:")
    print(f"Existing database will be deleted:")
    print(db_path)
    print()

    confirm = input(
        "Type RESET to continue: "
    ).strip()

    if confirm != "RESET":
        print("Cancelled.")
        return

    print()

    initialize = _initialize_module()
    remove_database_files(db_path)
    initialize.create_database(db_path)
    initialize.validate_database(db_path)

    print()
    print("Trading DB v2 created successfully.")


if __name__ == "__main__":
    main()
