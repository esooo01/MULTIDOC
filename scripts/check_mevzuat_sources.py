"""Resmî mevzuat kaynaklarının erişilebilirlik/değişiklik kontrolünü çalıştırır.

Kullanım (proje kökünden): python scripts/check_mevzuat_sources.py
Bu komut mevzuat metinlerini indirmez; kaynak sayfalarını izler.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.legal.source_monitor import check_official_sources, source_status  # noqa: E402


def main() -> int:
    db_path = ROOT / "data" / "mevzuat.db"
    results = check_official_sources(db_path)
    for item in results:
        print(f"[{item.status.upper()}] {item.name} (HTTP {item.http_status})")
        if item.detail:
            print(f"  {item.detail}")
        if item.parsed_counts:
            print("  MBS sayısal kapsam bilgisi:")
            for name, count in item.parsed_counts.items():
                print(f"    {name}: {count}")
    print("\nKaydedilmiş kaynak durumu:")
    print(json.dumps(source_status(db_path), ensure_ascii=False, indent=2))
    return 0 if all(item.status != "unavailable" for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
