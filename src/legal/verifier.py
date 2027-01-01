"""Deterministic audit of legal citations against the sources supplied to the LLM.

This module verifies that cited law/article identifiers and sufficiently long
quoted passages exist in the retrieved source set. It does NOT determine whether
the model's legal interpretation is correct or whether a source is currently in
force.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Mapping


@dataclass(frozen=True)
class CitationCheck:
    law_no: str | None
    article_no: str
    reference: str
    verified: bool
    detail: str


@dataclass(frozen=True)
class VerificationReport:
    citations: tuple[CitationCheck, ...]
    unsupported_quotes: tuple[str, ...]
    citation_marker_present: bool

    @property
    def status(self) -> str:
        if not self.citation_marker_present:
            return "missing_citations"
        if any(not item.verified for item in self.citations) or self.unsupported_quotes:
            return "needs_review"
        if not self.citations:
            return "needs_review"
        return "source_ids_verified"

    @property
    def verified_count(self) -> int:
        return sum(1 for item in self.citations if item.verified)

    @property
    def unverified_count(self) -> int:
        return sum(1 for item in self.citations if not item.verified)


_DEFAULT_LAW_ALIASES: dict[str, tuple[str, ...]] = {
    "1475": ("1475 sayılı iş kanunu",),
    "4857": ("iş kanunu", "is kanunu"),
    "6098": ("türk borçlar kanunu", "turk borclar kanunu", "tbk"),
    "6502": (
        "tüketicinin korunması hakkında kanun",
        "tuketicinin korunmasi hakkinda kanun",
        "tüketici kanunu",
        "tuketici kanunu",
    ),
}


def _fold(value: str) -> str:
    return " ".join(value.replace("İ", "i").replace("I", "ı").casefold().split())


def _canonical_article(value: str) -> str:
    """Normalize 'Madde 15', '15', and '15/A' to comparable identifiers."""
    value = _fold(value)
    prefix_match = re.search(r"\b(ek|geçici|gecici)\s+madde\s*(\d+(?:\s*/\s*[a-z])?)", value)
    if prefix_match:
        prefix = "geçici" if prefix_match.group(1) in {"geçici", "gecici"} else "ek"
        number = re.sub(r"\s+", "", prefix_match.group(2)).upper()
        return f"{prefix} madde {number}"
    match = re.search(r"\d+(?:\s*/\s*[a-z])?", value)
    if not match:
        return value.strip()
    return re.sub(r"\s+", "", match.group(0)).upper()


def _law_alias_map(
    source_laws: set[str], law_names: Mapping[str, str] | None
) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for law_no in source_laws | set(_DEFAULT_LAW_ALIASES):
        aliases[_fold(law_no)] = law_no
        for alias in _DEFAULT_LAW_ALIASES.get(law_no, ()):
            aliases[_fold(alias)] = law_no
        if law_names and law_no in law_names:
            aliases[_fold(law_names[law_no])] = law_no
    return aliases


_ORDINAL = re.compile(
    r"(\d{1,4})\s*['’]?\s*(?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü)\b", re.IGNORECASE
)
_NUMBER = (r"\d{1,4}(?!\d)(?:\s*/\s*[a-z]\b)?\.?"
           r"(?!\s*(?:ay|gün|yıl|hafta|saat|sayılı|tl|%))")
_LIST = rf"{_NUMBER}(?:\s*(?:,|ve|ile|veya)\s*{_NUMBER})+"
_MARKER = r"(?:\bmadde\w*|\bm\.|\bmd\.)"
_LIST_PATTERNS = (
    re.compile(rf"{_MARKER}\s*(?P<list>{_LIST})", re.IGNORECASE),
    re.compile(rf"(?P<list>{_LIST})\s*{_MARKER}", re.IGNORECASE),
)


def _list_citations(answer: str, results: list) -> list[tuple[str | None, str, str]]:
    """'madde 15 ve 99' gibi sayı listelerindeki diğer maddeleri de atıf sayar."""
    extra = []
    for pattern in _LIST_PATTERNS:
        for match in pattern.finditer(answer):
            numbers = [_canonical_article(n) for n in re.findall(
                r"\d{1,4}(?:\s*/\s*[a-z]\b)?", match.group("list"), re.IGNORECASE)]
            law = next((l for l, a, _ in results if l and a in numbers), None)
            known = {a for l, a, _ in results if l == law}
            extra += [(law, n, match.group(0).strip()) for n in numbers if n not in known]
    return extra


def _parse_citations(
    answer: str,
    source_laws: set[str],
    law_names: Mapping[str, str] | None,
) -> tuple[list[tuple[str | None, str, str]], bool]:
    """Return parsed (law number, article number, displayed reference) tuples."""
    answer = _ORDINAL.sub(r"\1.", answer)
    folded = _fold(answer)
    aliases = _law_alias_map(source_laws, law_names)
    results: list[tuple[str | None, str, str]] = []
    occupied: list[tuple[int, int]] = []

    # Numbered statute citation: '4857 sayılı İş Kanunu'nun 15. maddesi'.
    numbered_patterns = (
        re.compile(
            r"(?P<law>\b\d{4,6})\s*(?:sayılı\s*)?[^\n.;]{0,100}?"
            r"(?P<article>\d{1,4}(?:\s*/\s*[a-z])?)\s*\.?\s*(?:madde(?:si)?|m\.|md\.)",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?P<law>\b\d{4,6})\s*(?:sayılı\s*)?[^\n.;]{0,80}?"
            r"(?:madde(?:si)?|m\.|md\.)\s*(?P<article>\d{1,4}(?:\s*/\s*[a-z])?)",
            re.IGNORECASE,
        ),
    )
    for pattern in numbered_patterns:
        for match in pattern.finditer(answer):
            law_no = match.group("law")
            article_no = _canonical_article(match.group("article"))
            results.append((law_no, article_no, match.group(0).strip()))
            occupied.append(match.span())

    # Named statute citation: 'İş Kanunu'nun 15. maddesi' or 'TBK m. 445'.
    alias_patterns: list[tuple[str, str]] = sorted(
        aliases.items(), key=lambda item: len(item[0]), reverse=True
    )
    for alias, law_no in alias_patterns:
        escaped = re.escape(alias)
        pattern = re.compile(
            rf"{escaped}[^\n.;]{{0,45}}?(?P<article>\d{{1,4}}(?:\s*/\s*[a-z])?)"
            rf"\s*\.?\s*(?:madde(?:si)?|m\.|md\.)"
            rf"|{escaped}[^\n.;]{{0,35}}?(?:madde(?:si)?|m\.|md\.)\s*"
            rf"(?P<article2>\d{{1,4}}(?:\s*/\s*[a-z])?)",
            re.IGNORECASE,
        )
        for match in pattern.finditer(folded):
            article = match.group("article") or match.group("article2")
            span = match.span()
            if any(span[0] < end and span[1] > start for start, end in occupied):
                continue
            results.append((law_no, _canonical_article(article), answer[span[0]:span[1]].strip()))
            occupied.append(span)

    # Unqualified article references are resolvable only when exactly one
    # retrieved source has that article number. Otherwise they remain ambiguous.
    marker_pattern = re.compile(
        r"(?P<article>\d{1,4}(?:\s*/\s*[a-z])?)\s*\.?\s*(?:madde(?:si)?|m\.|md\.)"
        r"|(?:madde(?:si)?|m\.|md\.)\s*(?P<article2>\d{1,4}(?:\s*/\s*[a-z])?)",
        re.IGNORECASE,
    )
    for match in marker_pattern.finditer(answer):
        if any(match.start() < end and match.end() > start for start, end in occupied):
            continue
        article = _canonical_article(match.group("article") or match.group("article2"))
        results.append((None, article, match.group(0).strip()))

    results += _list_citations(answer, results)
    marker_present = bool(marker_pattern.search(answer))
    # Keep unique references in their first-seen order.
    unique: list[tuple[str | None, str, str]] = []
    seen: set[tuple[str | None, str]] = set()
    for item in results:
        key = (item[0], item[1])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique, marker_present


def _extract_quoted_passages(answer: str) -> list[str]:
    quotes: list[str] = []
    for pattern in (r"“([^”]{18,})”", r'"([^"\n]{18,})"', r"‘([^’]{18,})’"):
        quotes.extend(match.group(1).strip() for match in re.finditer(pattern, answer))
    return quotes


def verify_answer_citations(
    answer: str,
    sources: Iterable[tuple[str, str, str]],
    law_names: Mapping[str, str] | None = None,
) -> VerificationReport:
    """Check answer citations and long quotations against exactly the supplied sources.

    ``sources`` is the same tuple format returned by ``src.legal.assistant.search``:
    ``(law_no, article_no, article_text)``.
    """
    source_rows = list(sources)
    source_keys: set[tuple[str, str]] = set()
    article_to_laws: dict[str, set[str]] = {}
    source_texts: list[str] = []
    for law_no, article_no, article_text in source_rows:
        law = str(law_no)
        article = _canonical_article(str(article_no))
        source_keys.add((law, article))
        article_to_laws.setdefault(article, set()).add(law)
        source_texts.append(str(article_text))

    parsed, marker_present = _parse_citations(
        answer or "", {law for law, _ in source_keys}, law_names
    )
    # Kaynak maddenin kendi içinde andığı maddeler (ör. m.41 içinde "42 ve 43 üncü
    # maddeler"): cevapta kanun adı verilmeden tekrar edilirse yeni bir atıf sayılmaz.
    cross_refs = {
        article for text in source_texts
        for _, article, _ in _parse_citations(text, set(), None)[0]
    }
    citation_checks: list[CitationCheck] = []
    for law_no, article_no, reference in parsed:
        resolved_law = law_no
        if resolved_law is None and article_no not in article_to_laws and article_no in cross_refs:
            continue
        if resolved_law is None:
            matching_laws = article_to_laws.get(article_no, set())
            if len(matching_laws) == 1:
                resolved_law = next(iter(matching_laws))
                detail = "Tekil kaynak maddesiyle eşleşti."
            elif not matching_laws:
                detail = "Bu madde, modele verilen kaynaklar arasında yok."
            else:
                detail = "Madde numarası birden fazla kanunda bulunduğu için kanun belirsiz."
        elif (resolved_law, article_no) in source_keys:
            detail = "Kanun ve madde numarası verilen kaynaklarla eşleşti."
        else:
            detail = "Bu kanun/madde çifti modele verilen kaynaklar arasında yok."
        verified = resolved_law is not None and (resolved_law, article_no) in source_keys
        citation_checks.append(
            CitationCheck(resolved_law, article_no, reference, verified, detail)
        )

    combined_sources = "\n".join(source_texts)
    folded_sources = _fold(combined_sources)
    unsupported_quotes = tuple(
        quote for quote in _extract_quoted_passages(answer or "")
        if _fold(quote) not in folded_sources
    )
    return VerificationReport(
        citations=tuple(citation_checks),
        unsupported_quotes=unsupported_quotes,
        citation_marker_present=marker_present,
    )
