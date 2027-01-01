"""Manifest üzerinden yerel resmî mevzuat dosyalarını sürüm kontrollü içe aktarır."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.legal.legislation_ingest import import_manifest  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", default="mevzuat/manifest.json",
        help="Proje köküne göre JSON manifest yolu (varsayılan: mevzuat/manifest.json)",
    )
    args = parser.parse_args()
    manifest_path = (ROOT / args.manifest).resolve()
    if ROOT not in manifest_path.parents:
        parser.error("Manifest proje klasörünün içinde olmalıdır.")
    results = import_manifest(ROOT, manifest_path)
    for result in results:
        label = "ZATEN VAR" if result.already_present else "İNCELEME BEKLİYOR"
        print(
            f"[{label}] {result.document_key} — {result.title}: "
            f"{result.article_count} madde | SHA-256: {result.version_sha256[:16]}…"
        )
    print("\nNot: Yeni sürümler hukuki doğrulama yapılana kadar arama sonuçlarında kullanılmaz.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
