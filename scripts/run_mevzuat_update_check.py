"""Takvime göre resmî mevzuat kaynak kontrolü ve inceleme uyarıları."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.legal.legislation_updates import run_scheduled_update_check, list_update_alerts  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/mevzuat.db", help="Proje köküne göre SQLite dosyası")
    parser.add_argument("--force", action="store_true", help="Kontrol aralığını beklemeden tüm kaynakları kontrol et")
    parser.add_argument("--timeout", type=int, default=15, help="Her kaynak için zaman aşımı (saniye)")
    parser.add_argument("--json", dest="json_path", help="Raporu belirtilen JSON dosyasına yaz")
    args = parser.parse_args()

    db_path = (ROOT / args.db).resolve()
    if ROOT not in db_path.parents:
        parser.error("Veritabanı yolu proje klasörünün içinde olmalıdır.")
    if args.timeout < 3 or args.timeout > 60:
        parser.error("--timeout 3 ile 60 saniye arasında olmalıdır.")

    report = run_scheduled_update_check(db_path, force=args.force, timeout=args.timeout)
    report["open_alerts"] = list_update_alerts(db_path, "open")
    output = json.dumps(report, ensure_ascii=False, indent=2)
    print(output)
    if args.json_path:
        json_path = (ROOT / args.json_path).resolve()
        if ROOT not in json_path.parents:
            parser.error("JSON rapor yolu proje klasörünün içinde olmalıdır.")
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(output + "\n", encoding="utf-8")
    return 0 if not any(item["status"] == "unavailable" for item in report["checks"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())
