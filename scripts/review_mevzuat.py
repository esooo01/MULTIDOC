"""İçe aktarılan mevzuat sürümlerini yerel incelemeci hesabıyla yönetir.

Örnek:
  python scripts/review_mevzuat.py list
  python scripts/review_mevzuat.py decide --version-id 1 --decision approved --reviewer "Elif" --note "Resmî kaynak ve metin kontrol edildi"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.legal.approved_legislation import list_pending_review, review_legislation_version  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/mevzuat.db", help="Proje köküne göre SQLite yolu")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="İnceleme bekleyen sürümleri listele")
    decide = sub.add_parser("decide", help="Bir sürümü onayla veya reddet")
    decide.add_argument("--version-id", type=int, required=True)
    decide.add_argument("--decision", choices=["approved", "rejected"], required=True)
    decide.add_argument("--reviewer", required=True)
    decide.add_argument("--note", required=True)
    args = parser.parse_args()
    db_path = (ROOT / args.db).resolve()
    if ROOT not in db_path.parents:
        parser.error("Veritabanı yolu proje klasörü içinde olmalıdır.")
    if args.command == "list":
        print(json.dumps(list_pending_review(db_path), ensure_ascii=False, indent=2))
        return 0
    review_legislation_version(
        db_path, args.version_id, args.decision, reviewer=args.reviewer, note=args.note
    )
    print(f"Sürüm {args.version_id}: {args.decision}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
