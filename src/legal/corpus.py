"""Sürüm bilgili mevzuat korpusu ve SQLite/FTS5 arama altyapısı.

Bu modül yalnızca projede bulunan ve içeriği doğrulanabilen kaynakları içe aktarır.
Mevzuat kapsamının tamamını temsil ettiği iddiasında bulunmaz.
"""
from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import pymupdf

SCHEMA_VERSION = 1
LAW_METADATA = {
    "1475": {"title": "Eski İş Kanunu (yalnız 14. madde yürürlükte)", "short_title": "1475 sayılı İş Kanunu"},
    "4857": {"title": "İş Kanunu", "short_title": "4857 sayılı İş Kanunu"},
    "6098": {"title": "Türk Borçlar Kanunu", "short_title": "6098 sayılı Türk Borçlar Kanunu"},
    "6502": {"title": "Tüketicinin Korunması Hakkında Kanun", "short_title": "6502 sayılı Kanun"},
}

# Bilinen adlar; listede olmayan kanun "N sayılı mevzuat" diye görünür.
KNOWN_TITLES = {
    "2709": "Türkiye Cumhuriyeti Anayasası", "4721": "Türk Medeni Kanunu",
    "5237": "Türk Ceza Kanunu", "5271": "Ceza Muhakemesi Kanunu",
    "6100": "Hukuk Muhakemeleri Kanunu", "2004": "İcra ve İflas Kanunu",
    "6102": "Türk Ticaret Kanunu", "6698": "Kişisel Verilerin Korunması Kanunu",
    "2577": "İdari Yargılama Usulü Kanunu", "657": "Devlet Memurları Kanunu",
}


def law_metadata(law_no: str) -> dict[str, str]:
    title = KNOWN_TITLES.get(law_no)
    return LAW_METADATA.get(law_no) or {
        "title": title or f"{law_no} sayılı mevzuat",
        "short_title": title or f"{law_no} sayılı mevzuat",
    }


# Madde başlıkları PDF metin çıkarımında bazen satır başında, bazen satır sonunda gelir.
ARTICLE_HEADING = re.compile(
    r"(?im)^\s*((?:(?:EK|GEÇİCİ)\s+)?MADDE\s+([0-9]+(?:\s*/\s*[A-Z])?))\s*[-–—.]?\s*"
)

@dataclass(frozen=True)
class Article:
    law_no: str
    article_no: str
    text: str

@dataclass(frozen=True)
class ImportResult:
    law_no: str
    title: str
    article_count: int
    content_sha256: str
    source_path: str
    imported_at: str


def normalize_text(value: str) -> str:
    value = value.replace("\u00ad", "")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def extract_pdf_text(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Mevzuat PDF dosyası bulunamadı: {path}")
    with pymupdf.open(path) as pdf:
        return "\n".join(page.get_text("text") for page in pdf)


def split_articles(law_no: str, raw_text: str) -> list[Article]:
    """Metni madde başlıklarına böler; başlık bulunmazsa sessizce uydurma kayıt üretmez."""
    text = normalize_text(raw_text)
    matches = list(ARTICLE_HEADING.finditer(text))
    fragments: dict[str, list[str]] = {}
    order: list[str] = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = normalize_text(text[start:end])
        article_no = re.sub(r"\s+", " ", match.group(1)).strip(" -–—.")
        # PDF içindekiler tablosu ve madde metni aynı başlığı tekrar edebilir.
        if len(body) <= len(match.group(0).strip()) + 5:
            continue
        if article_no not in fragments:
            fragments[article_no] = []
            order.append(article_no)
        fragments[article_no].append(body)
    return [Article(law_no, number, "\n".join(parts)) for number, parts in ((n, fragments[n]) for n in order)]


def initialize_database(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS corpus_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS laws (
            law_no TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            short_title TEXT NOT NULL,
            source_name TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            imported_at TEXT NOT NULL,
            coverage_status TEXT NOT NULL DEFAULT 'source_imported'
        );
        CREATE TABLE IF NOT EXISTS law_articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            law_no TEXT NOT NULL REFERENCES laws(law_no) ON DELETE CASCADE,
            article_no TEXT NOT NULL,
            article_text TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            UNIQUE(law_no, article_no)
        );
        CREATE INDEX IF NOT EXISTS idx_law_articles_law_no ON law_articles(law_no);
        CREATE VIRTUAL TABLE IF NOT EXISTS law_articles_fts USING fts5(
            law_no UNINDEXED, article_no UNINDEXED, article_text
        );
        """)
        conn.execute(
            "INSERT INTO corpus_meta(key,value) VALUES('schema_version',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(SCHEMA_VERSION),)
        )


def import_law_pdf(db_path: Path, pdf_path: Path, law_no: str) -> ImportResult:
    if not law_no.isdigit():
        raise ValueError(f"Tanımlanmamış kanun numarası: {law_no}")
    raw_text = extract_pdf_text(pdf_path)
    articles = split_articles(law_no, raw_text)
    if law_no == "1475":  # yalnız 14. madde (kıdem tazminatı) yürürlükte
        articles = [a for a in articles if a.article_no.split()[-1] == "14"
                    and a.article_no.lower().startswith("madde")]
    if not articles:
        raise ValueError(f"PDF içinden madde başlıkları çıkarılamadı: {pdf_path.name}")
    digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    imported_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    meta = law_metadata(law_no)
    initialize_database(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM law_articles_fts WHERE law_no=?", (law_no,))
        conn.execute("DELETE FROM law_articles WHERE law_no=?", (law_no,))
        conn.execute(
            "INSERT INTO laws(law_no,title,short_title,source_name,source_sha256,imported_at,coverage_status) "
            "VALUES(?,?,?,?,?,?, 'source_imported') "
            "ON CONFLICT(law_no) DO UPDATE SET title=excluded.title,short_title=excluded.short_title,"
            "source_name=excluded.source_name,source_sha256=excluded.source_sha256,"
            "imported_at=excluded.imported_at,coverage_status='source_imported'",
            (law_no, meta["title"], meta["short_title"], pdf_path.name, digest, imported_at),
        )
        for article in articles:
            article_digest = hashlib.sha256(article.text.encode("utf-8")).hexdigest()
            conn.execute(
                "INSERT INTO law_articles(law_no,article_no,article_text,content_sha256) VALUES(?,?,?,?)",
                (law_no, article.article_no, article.text, article_digest),
            )
            conn.execute(
                "INSERT INTO law_articles_fts(law_no,article_no,article_text) VALUES(?,?,?)",
                (law_no, article.article_no, article.text),
            )
    return ImportResult(law_no, meta["title"], len(articles), digest, str(pdf_path), imported_at)


_SEARCH_STOP_WORDS = {
    "nedir", "nasıl", "nasil", "için", "icin", "ile", "veya", "midir", "mıdır",
    "olan", "olur", "olabilir", "hangi", "zaman", "gibi", "daha", "ben", "bir",
    "kaç", "kac", "var", "mi", "mı", "mu", "mü", "en", "ne", "bu", "şu",
    "su", "da", "de", "göre", "gore", "sayılı", "sayili", "kanun", "kanunu", "türk", "borçlar", "türkçede",
    "kanununa", "kanunun", "kanununda", "iş", "is", "madde", "maddesi", "hükmü",
    "hükmünde", "hukum", "hukumde", "olarak", "üzere", "uzere", "kadar",
    "edilir", "edilmesi", "sayilan", "yılında", "yilinda", "tarihinde", "tarihli",
}

_TURKISH_NUMBER_WORDS = (
    "sıfır|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|onbir|oniki|"
    "onüç|ondört|onbeş|onaltı|onyedi|onsekiz|ondokuz|yirmi|otuz|kırk|"
    "elli|altmış|yetmiş|seksen|doksan|yüz|bin"
)


def _fold_search_text(value: str) -> str:
    """Türkçe büyük/küçük I dönüşümünü koruyarak arama metnini sadeleştirir."""
    return value.replace("İ", "i").replace("I", "ı").lower()


def _search_terms(query: str) -> list[str]:
    terms = []
    for token in re.findall(r"[0-9]+|[a-zçğıöşü]+", _fold_search_text(query)):
        if token.isdigit() or len(token) < 2 or token in _SEARCH_STOP_WORDS:
            continue
        if token not in terms:
            terms.append(token)
    return terms


def _detect_quantity_intent(query: str) -> tuple[str | None, str | None]:
    """Soruda süre/miktar sınırı soruluyorsa birim ve yön bilgisini çıkarır."""
    folded = _fold_search_text(query)
    unit_match = re.search(r"\b(ay|yıl|yil|gün|gun|hafta|saat|haftalık|yıllık)\b", folded)
    if not unit_match:
        return None, None
    unit = unit_match.group(1)
    if unit == "yil":
        unit = "yıl"
    elif unit == "gun":
        unit = "gün"
    direction = None
    if re.search(r"en\s+fazla|en\s+çok|azami|üst\s+sınır|ust\s+sinir|aşamaz|asamaz", folded):
        direction = "max"
    elif re.search(r"en\s+az|asgari|alt\s+sınır|alt\s+sinir|minimum", folded):
        direction = "min"
    return unit, direction


def _has_numeric_limit_evidence(text: str, unit: str, direction: str) -> bool:
    """Madde metninin sorulan birim için sayısal sınır içerip içermediğini denetler."""
    folded = _fold_search_text(text)
    number = rf"(?:\d+|{_TURKISH_NUMBER_WORDS})"
    if unit in {"ay", "hafta", "saat", "gün", "yıl", "haftalık", "yıllık"}:
        unit_pattern = rf"{re.escape(unit)}"
    else:
        return False
    quantity = re.search(rf"\b{number}\s*{unit_pattern}\b", folded)
    if not quantity:
        # Türkçe çekimli biçimler: 'dört aya', 'iki yıldan' vb.
        quantity = re.search(rf"\b{number}\s*{unit_pattern}(?:a|e|ı|i|u|ü|dan|den|tan|ten)?\b", folded)
    if not quantity:
        return False
    if direction == "max":
        return bool(re.search(r"en\s+çok|en\s+fazla|azami|kadar|aşamaz|asamaz|geçemez|gecemez|üst sınır|ust sinir", folded))
    if direction == "min":
        return bool(re.search(r"en\s+az|asgari|alt sınır|alt sinir|az\s+olamaz", folded))
    return True


def search_articles(db_path: Path, query: str, limit: int = 10) -> list[dict[str, object]]:
    """İlgililik puanlı FTS5 araması ve temel anlamsal/biçimsel filtreler.

    Açıkça belirtilen kanun ve madde numarası filtre olarak kullanılır. Çok
    kelimeli sorularda tek bir genel kelimenin sonuçları doldurması engellenir.
    Süre/miktar sınırı sorularında ise kaynak maddenin aynı birim için sayısal
    sınır ve sınır ifadesi içermesi aranır.
    """
    if not query or not query.strip():
        return []
    if limit < 1 or limit > 100:
        raise ValueError("limit 1 ile 100 arasında olmalıdır")
    if not db_path.is_file():
        return []

    folded_query = _fold_search_text(query)
    law_filter = next(
        (law_no for law_no in [*LAW_METADATA, *KNOWN_TITLES,
                                *(p.stem for p in (db_path.parent.parent / "mevzuat").glob("*.pdf"))] if re.search(rf"\b{law_no}\b", folded_query)),
        None,
    )
    # Bilinmeyen bir numara ancak açıkça '... sayılı Kanun' biçiminde yazılmışsa
    # kanun filtresi kabul edilir; tarih/yıl gibi sayıları yanlışlıkla kanun sanma.
    unknown_law = re.search(
        r"\b(\d{4,6})\s+sayılı\s+kanun(?:u|a|da|dan|unun|unda)?\b",
        folded_query,
    )
    if not law_filter and unknown_law:
        return []

    article_match = re.search(r"\bmadde(?:si)?\s*(\d+(?:\s*/\s*[A-Z])?)", query, re.IGNORECASE)
    article_filter = re.sub(r"\s+", " ", article_match.group(1)).strip() if article_match else None

    terms = _search_terms(query)
    if not terms and not article_filter:
        return []

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if article_filter:
            sql = (
                "SELECT a.law_no,a.article_no,a.article_text,l.title "
                "FROM law_articles a JOIN laws l ON l.law_no=a.law_no "
                "WHERE upper(a.article_no)=upper(?) OR upper(a.article_no) LIKE upper(?)"
            )
            params: list[object] = [article_filter, f"% {article_filter}"]
            if law_filter:
                sql += " AND a.law_no=?"
                params.append(law_filter)
            sql += " LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            if rows:
                return [dict(row, relevance_score=1.0, matched_terms="açık madde atfı") for row in rows]

        if not terms:
            return []
        # Dört ve üzeri harfli sorgu terimlerinde FTS5 önek araması, Türkçe
        # çekim eklerini (örn. 'yasağı' -> 'yasağının') kısmen karşılar.
        match_query = " OR ".join(
            f'"{term.replace(chr(34), chr(34) * 2)}"*' if len(term) >= 4
            else f'"{term.replace(chr(34), chr(34) * 2)}"'
            for term in terms
        )
        sql = (
            "SELECT f.law_no,f.article_no,f.article_text,l.title "
            "FROM law_articles_fts f JOIN laws l ON l.law_no=f.law_no "
            "WHERE law_articles_fts MATCH ?"
        )
        params = [match_query]
        if law_filter:
            sql += " AND f.law_no=?"
            params.append(law_filter)
        sql += " ORDER BY bm25(law_articles_fts) LIMIT ?"
        params.append(min(max(limit * 40, 200), 2000))
        candidates = conn.execute(sql, params).fetchall()

        doc_count = conn.execute("SELECT COUNT(*) FROM law_articles").fetchone()[0] or 1
        document_frequency: dict[str, int] = {}
        for term in terms:
            try:
                document_frequency[term] = conn.execute(
                    "SELECT COUNT(*) FROM law_articles_fts WHERE law_articles_fts MATCH ?",
                    ((f'"{term}"*' if len(term) >= 4 else f'"{term}"'),),
                ).fetchone()[0]
            except sqlite3.OperationalError:
                document_frequency[term] = doc_count

    import math
    idf = {
        term: 1.0 + math.log((doc_count + 1) / (document_frequency[term] + 1))
        for term in terms
    }
    # Korpusta hiç geçmeyen kelime (df=0) tüm sonuçları elememeli.
    rare_order = sorted([t for t in terms if document_frequency[t]], key=lambda term: (document_frequency[term], -len(term)))
    rare_terms = set(rare_order[:2])
    anchor_term = rare_order[0] if rare_order else None
    quantity_unit, quantity_direction = _detect_quantity_intent(query)

    ranked: list[tuple[float, dict[str, str]]] = []
    for row in candidates:
        body = _fold_search_text(str(row["article_text"]))
        body_tokens = set(re.findall(r"[a-zçğıöşü]+", body))
        matched = [
            term for term in terms
            if term in body_tokens or (len(term) >= 4 and any(token.startswith(term) for token in body_tokens))
        ]
        if not matched:
            continue
        minimum_matches = 1 if len(terms) == 1 else max(2, (len(terms) + 2) // 3)
        if len(matched) < minimum_matches:
            continue
        if len(terms) >= 3:
            # En nadir terim, sorunun asıl konusunu temsil eden bağlantı noktasıdır.
            # Örn. 'deneme süresi ... ay' sorgusunda yalnızca 'ay' kelimesini içeren
            # ücret/izin maddeleri böylece sonuçlara giremez.
            if anchor_term and anchor_term not in matched and not (set(matched) & (rare_terms - {anchor_term})):
                continue
            if anchor_term and document_frequency[anchor_term] <= max(30, int(doc_count * 0.15)) and anchor_term not in matched:
                continue
        if quantity_unit and quantity_direction:
            if not _has_numeric_limit_evidence(body, quantity_unit, quantity_direction):
                continue

        phrase_hits = sum(
            1 for left, right in zip(terms, terms[1:]) if f"{left} {right}" in body
        )
        coverage = len(matched) / len(terms)
        term_weight = sum(idf[term] for term in matched)
        score = term_weight + (coverage * 2.0) + (phrase_hits * 2.5)
        if quantity_unit and quantity_direction:
            score += 4.0
        result = dict(row)
        result["relevance_score"] = round(score, 4)
        result["matched_terms"] = ", ".join(matched)
        ranked.append((score, result))

    ranked.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in ranked[:limit]]


def corpus_status(db_path: Path) -> list[dict[str, object]]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT l.law_no,l.title,l.source_name,l.imported_at,l.coverage_status,"
            "COUNT(a.id) AS article_count FROM laws l LEFT JOIN law_articles a "
            "ON a.law_no=l.law_no GROUP BY l.law_no ORDER BY l.law_no"
        ).fetchall()
    return [dict(row) for row in rows]


def import_project_pdfs(project_root: Path, db_path: Path | None = None) -> list[ImportResult]:
    source_dir = project_root / "mevzuat"
    target_db = db_path or project_root / "data" / "mevzuat.db"
    results = []
    for source in sorted(source_dir.glob("*.pdf")):
        if not source.stem.isdigit():
            continue
        try:
            results.append(import_law_pdf(target_db, source, source.stem))
        except Exception:  # bozuk veya taranmış tek bir PDF diğerlerini durdurmasın
            logging.getLogger(__name__).exception("Mevzuat PDF'i aktarılamadı: %s", source.name)
    return results
