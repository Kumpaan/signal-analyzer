#!/usr/bin/env python3
"""Launch SignalScope — offline desktop mixed-signals analyzer."""

from __future__ import annotations

import argparse
import tkinter as tk
from pathlib import Path

from signal_analyzer.app import SignalScopeApp
from signal_analyzer.storage import DEFAULT_DB_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="SignalScope — Local Mixed Signals Analyzer")
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Path to local SQLite database (default: {DEFAULT_DB_PATH})",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Seed sample [Demo] profiles if the database is empty before launching",
    )
    args = parser.parse_args()

    root = tk.Tk()
    app = SignalScopeApp(root, db_path=args.db)
    if args.demo and not app.people:
        seeded = app.storage.seed_demo_data()
        if seeded and seeded[0].id is not None:
            app.selected_person_id = seeded[0].id
        app.refresh_all()
    root.mainloop()


if __name__ == "__main__":
    main()
