"""Onaylı mevzuatı mevzuat/onayli.json dosyasına yazar (sonra GitHub'a gönderin)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.legal.publish import PUBLISHED, export_published  # noqa: E402

if __name__ == "__main__":
    count = export_published(ROOT, ROOT / "data" / "mevzuat.db")
    print(f"{count} onaylı sürüm {PUBLISHED} dosyasına yazıldı.")
