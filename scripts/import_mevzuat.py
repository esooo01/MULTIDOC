"""Projede bulunan mevzuat PDF'lerini data/mevzuat.db dosyasına aktarır."""
from pathlib import Path

from src.legal.corpus import corpus_status, import_project_pdfs

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    results = import_project_pdfs(ROOT)

    for result in results:
        print(
            f"{result.law_no} - {result.title}: "
            f"{result.article_count} madde içe aktarıldı"
        )

    print("\nMevzuat kapsamı (yalnızca projedeki kaynaklar):")

    for row in corpus_status(ROOT / "data" / "mevzuat.db"):
        print(
            f"- {row['law_no']} {row['title']}: "
            f"{row['article_count']} kayıt"
        )
