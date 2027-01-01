"""Idempotent Compare-And-Swap (CAS) repair script for stale `dishes.description` rows (MOB-003).

Usage:
    .venv\\Scripts\\python.exe scripts/seed/repair_dish_descriptions.py --dry-run
    .venv\\Scripts\\python.exe scripts/seed/repair_dish_descriptions.py --apply
"""

import argparse
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from server.app.dbs.session import SessionLocal
from server.app.services.restaurant.menu_align_service import RestaurantMenuAlignService


def main() -> int:
    parser = argparse.ArgumentParser(description="CAS repair for mismatched template dishes.description rows.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="Inspect without mutating the database (default).")
    group.add_argument("--apply", action="store_true", help="Apply CAS description-only updates to the database.")
    args = parser.parse_args()

    dry_run = not args.apply
    with SessionLocal() as db:
        result = RestaurantMenuAlignService.repair_mismatched_dish_descriptions(db, dry_run=dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
