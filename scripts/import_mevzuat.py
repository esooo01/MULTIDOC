"""Projede bulunan mevzuat PDF'lerini data/mevzuat.db dosyasına aktarır.

Kullanım (proje kök dizininden): python scripts/import_mevzuat.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.legal.corpus import corpus_status, import_project_pdfs  # noqa: E402


def main() -> int:
    results = import_project_pdfs(ROOT)
    if not results:
        print("Hiçbir mevzuat PDF'i bulunamadı. Beklenen klasör: mevzuat/")
        return 1

    for result in results:
        print(
            f"{result.law_no} - {result.title}: "
            f"{result.article_count} madde kaydı aktarıldı"
        )

    print("\nMevzuat kapsamı (yalnızca projedeki kaynak PDF'ler):")
    for row in corpus_status(ROOT / "data" / "mevzuat.db"):
        print(
            f"- {row['law_no']} {row['title']}: "
            f"{row['article_count']} kayıt; kaynak: {row['source_name']}"
        )
    print("\nAktarım tamamlandı. Bu çıktı mevzuatın eksiksiz veya güncel olduğunu kanıtlamaz.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

