"""Anlamsal çelişki analizi: embedding + LLM ve çevrimdışı (TF-IDF/kural) fallback."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field

from src.core.exceptions import AIProviderError
from src.detection.rules import DocumentContent
from src.interfaces.ai_provider import (
    BaseEmbeddingProvider,
    BaseLLMProvider,
    NullEmbeddingProvider,
    NullLLMProvider,
)
from src.models.analysis import Finding
from src.models.document import SourceRef
from src.models.enums import FindingType, RiskLevel

_TOKEN_RE = re.compile(r"[a-zçğıöşü0-9]+")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_PERCENT_RE = re.compile(r"%\s*(\d+(?:[.,]\d+)?)")
_DURATION_RE = re.compile(r"\b(\d+)\s*(gün|hafta|ay|yıl)\b")

_STOPWORDS = {
    "ve", "veya", "ile", "bir", "bu", "şu", "o", "için", "olarak", "gibi",
    "kadar", "daha", "en", "her", "tüm", "olan", "olup", "ise", "de", "da",
    "ki", "mi", "mı", "mu", "mü", "madde", "taraf", "taraflar", "belge",
    "the", "and", "or", "for", "of", "to", "in", "is", "are", "with", "that",
}

# Türkçe karşıt anlam / kutup çiftleri: (olumlu/birinci ifade, olumsuz/karşıt ifade)
_OPPOSING_PATTERNS: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    (
        "kapsam (dahil/hariç)",
        re.compile(r"\bdahil(?:dir)?\b(?!\s+değil)"),
        re.compile(r"\bhariç(?:tir)?\b|\bdahil\s+değil(?:dir)?\b"),
    ),
    (
        "izin (izinli/yasak)",
        re.compile(r"\b(?:serbest(?:tir)?|izinli(?:dir)?|mümkün(?:dür)?)\b(?!\s+değil)"),
        re.compile(r"\byasak(?:tır)?\b|\b(?:serbest|izinli|mümkün)\s+değil(?:dir)?\b"),
    ),
    (
        "sorumluluk",
        re.compile(r"\bsorumlu(?:dur)?\b(?!\s+değil)"),
        re.compile(r"\bsorumlu\s+değil(?:dir)?\b|\bsorumsuz(?:dur)?\b"),
    ),
    ("ödeme", re.compile(r"\bödenir\b"), re.compile(r"\bödenmez\b")),
    ("iade", re.compile(r"\biade\s+edilir\b"), re.compile(r"\biade\s+edilmez\b")),
    ("kapsama", re.compile(r"\bkapsar\b"), re.compile(r"\bkapsamaz\b")),
    ("iptal", re.compile(r"\biptal\s+edilebilir\b"), re.compile(r"\biptal\s+edilemez\b")),
    ("fesih", re.compile(r"\bfeshedilebilir\b"), re.compile(r"\bfeshedilemez\b")),
    ("devir", re.compile(r"\bdevredilebilir\b"), re.compile(r"\bdevredilemez\b")),
    (
        "zorunluluk",
        re.compile(r"\bzorunlu(?:dur)?\b(?!\s+değil)"),
        re.compile(r"\bzorunlu\s+değil(?:dir)?\b"),
    ),
    ("varlık (vardır/yoktur)", re.compile(r"\bvardır\b"), re.compile(r"\byoktur\b")),
    (
        "geçerlilik",
        re.compile(r"\bgeçerli(?:dir)?\b(?!\s+değil)"),
        re.compile(r"\bgeçersiz(?:dir)?\b|\bgeçerli\s+değil(?:dir)?\b"),
    ),
)

_LLM_SYSTEM_PROMPT = (
    "Sen kurumsal belge doğrulama uzmanısın. Sana farklı belgelerden alınmış benzer konulu "
    "cümle çiftleri verilecek. Yalnızca gerçek anlam çelişkisi (kapsam, yükümlülük, sorumluluk, "
    "süre, oran veya koşul çelişkisi) olan çiftleri JSON olarak bildir. "
    "Kesinlikle uydurma bilgi ekleme. "
    'Yanıt biçimi: {"contradictions": [{"pair_index": 0, "title": "...", '
    '"description": "...", "rationale": "...", "confidence": 0.85, "recommendation": "..."}]}'
)


def _fold(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _tokenize(text: str) -> list[str]:
    tokens = _TOKEN_RE.findall(_fold(text))
    return [t for t in tokens if len(t) > 1 and t not in _STOPWORDS and not t.isdigit()]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """İki vektör arasındaki kosinüs benzerliğini [−1.0, 1.0] aralığında hesaplar."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


@dataclass(frozen=True)
class Statement:
    """Kaynak referansıyla birlikte tekil belge ifadesi / cümlesi."""

    doc_index: int
    document_name: str
    text: str
    source: SourceRef


@dataclass(frozen=True)
class CandidatePair:
    """Farklı belgelerden yüksek konu benzerliğine sahip ifade çifti."""

    first: Statement
    second: Statement
    similarity: float
    similarity_method: str  # "embedding" | "lexical_tfidf"


@dataclass
class SemanticAnalysisResult:
    """Anlamsal analiz sonucu ve kullanılan yöntem/fallback özeti."""

    findings: list[Finding] = field(default_factory=list)
    ai_used: bool = False
    provider_name: str = "none"
    analysis_method: str = "rule"  # "rule" | "embedding" | "llm" | "hybrid"
    candidate_pairs: int = 0
    fallback_used: bool = False
    warning: str = ""


def extract_statements(
    documents: list[DocumentContent],
    *,
    min_length: int = 18,
    max_per_document: int = 40,
) -> list[Statement]:
    """Belgelerden anlamlı cümle/ifadeleri kaynak konumlarıyla çıkarır."""
    statements: list[Statement] = []
    for doc_index, doc in enumerate(documents):
        seen: set[str] = set()
        count = 0
        for page in doc.pages:
            raw_parts = _SENTENCE_SPLIT_RE.split(page.text or "")
            for part in raw_parts:
                cleaned = " ".join(part.split())
                if len(cleaned) < min_length:
                    continue
                key = _fold(cleaned)
                if key in seen:
                    continue
                seen.add(key)
                source = SourceRef(
                    document_id=doc.document_id or f"doc-{doc_index}",
                    document_name=doc.name,
                    page_number=page.index + 1,
                    excerpt=cleaned[:200],
                )
                statements.append(
                    Statement(
                        doc_index=doc_index,
                        document_name=doc.name,
                        text=cleaned[:400],
                        source=source,
                    )
                )
                count += 1
                if count >= max_per_document:
                    break
            if count >= max_per_document:
                break
    return statements


def _tfidf_vectors(texts: list[str]) -> list[dict[str, float]]:
    tokenized = [_tokenize(text) for text in texts]
    doc_freq: Counter[str] = Counter()
    for tokens in tokenized:
        doc_freq.update(set(tokens))
    total = len(texts) or 1
    vectors: list[dict[str, float]] = []
    for tokens in tokenized:
        tf = Counter(tokens)
        vec = {
            token: (freq / max(len(tokens), 1)) * (math.log((total + 1) / (doc_freq[token] + 1)) + 1.0)
            for token, freq in tf.items()
        }
        vectors.append(vec)
    return vectors


def _sparse_cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    if not common:
        return 0.0
    dot = sum(a[k] * b[k] for k in common)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _extract_percents(text: str) -> set[str]:
    return {m.group(1).replace(",", ".") for m in _PERCENT_RE.finditer(text)}


def _extract_durations(text: str) -> set[tuple[str, str]]:
    return {(m.group(1), m.group(2)) for m in _DURATION_RE.finditer(_fold(text))}


def _detect_fallback_contradiction(first: Statement, second: Statement) -> tuple[str, str] | None:
    """Kural tabanlı karşıt kutup, yüzde ve süre çelişkisi denetimi."""
    t1 = _fold(first.text)
    t2 = _fold(second.text)
    if t1 == t2:
        return None

    for label, pos_re, neg_re in _OPPOSING_PATTERNS:
        if (pos_re.search(t1) and neg_re.search(t2)) or (neg_re.search(t1) and pos_re.search(t2)):
            return (
                f"Karşıt ifade ({label})",
                f"'{first.document_name}' ve '{second.document_name}' belgelerinde "
                f"aynı konuya ilişkin karşıt '{label}' ifadesi bulundu.",
            )

    p1, p2 = _extract_percents(t1), _extract_percents(t2)
    if p1 and p2 and p1 != p2:
        return (
            "Oran (%) çelişkisi",
            f"{first.document_name}: {', '.join(sorted(p1))}% — "
            f"{second.document_name}: {', '.join(sorted(p2))}%",
        )

    d1, d2 = _extract_durations(t1), _extract_durations(t2)
    if d1 and d2 and d1 != d2:
        units1 = {u for _, u in d1}
        units2 = {u for _, u in d2}
        if units1 & units2:
            s1 = ", ".join(f"{n} {u}" for n, u in sorted(d1))
            s2 = ", ".join(f"{n} {u}" for n, u in sorted(d2))
            return (
                "Süre çelişkisi",
                f"{first.document_name}: {s1} — {second.document_name}: {s2}",
            )

    return None


class SemanticAnalyzer:
    """Embedding + LLM tabanlı, çevrimdışı fallback destekli anlamsal analiz motoru."""

    def __init__(
        self,
        *,
        llm_provider: BaseLLMProvider | None = None,
        embedding_provider: BaseEmbeddingProvider | None = None,
        lexical_threshold: float = 0.28,
        embedding_threshold: float = 0.78,
        max_candidates: int = 12,
    ) -> None:
        self._llm = llm_provider or NullLLMProvider()
        self._embedding = embedding_provider or NullEmbeddingProvider()
        self._lexical_threshold = lexical_threshold
        self._embedding_threshold = embedding_threshold
        self._max_candidates = max_candidates

    def _find_candidate_pairs(
        self, statements: list[Statement]
    ) -> tuple[list[CandidatePair], bool, str]:
        """Farklı belgelerdeki benzer ifade çiftlerini (embedding veya TF-IDF) bulur."""
        if len(statements) < 2:
            return [], False, ""

        use_embedding = self._embedding.is_available
        warning = ""
        similarity_method = "lexical_tfidf"
        dense_vectors: list[list[float]] | None = None

        if use_embedding:
            try:
                dense_vectors = self._embedding.embed([s.text for s in statements])
                similarity_method = "embedding"
            except Exception as exc:
                use_embedding = False
                warning = f"Embedding sağlayıcısı kullanılamadı, yerel benzerlik kullanıldı ({exc})."

        sparse_vectors = None if dense_vectors is not None else _tfidf_vectors([s.text for s in statements])
        threshold = self._embedding_threshold if dense_vectors is not None else self._lexical_threshold

        candidates: list[CandidatePair] = []
        for i in range(len(statements)):
            for j in range(i + 1, len(statements)):
                s1, s2 = statements[i], statements[j]
                if s1.doc_index == s2.doc_index:
                    continue
                if _fold(s1.text) == _fold(s2.text):
                    continue
                if dense_vectors is not None:
                    score = cosine_similarity(dense_vectors[i], dense_vectors[j])
                else:
                    assert sparse_vectors is not None
                    score = _sparse_cosine(sparse_vectors[i], sparse_vectors[j])
                if score >= threshold:
                    candidates.append(CandidatePair(s1, s2, score, similarity_method))

        candidates.sort(key=lambda pair: pair.similarity, reverse=True)
        return candidates[: self._max_candidates], use_embedding, warning

    def _analyze_with_llm(self, pairs: list[CandidatePair]) -> list[Finding]:
        payload = [
            {
                "pair_index": idx,
                "similarity": round(pair.similarity, 3),
                "doc_a": pair.first.document_name,
                "text_a": pair.first.text,
                "doc_b": pair.second.document_name,
                "text_b": pair.second.text,
            }
            for idx, pair in enumerate(pairs)
        ]
        user_prompt = (
            "Aşağıdaki ifade çiftlerini anlam çelişkisi açısından incele:\n"
            + json.dumps(payload, ensure_ascii=False, indent=2)
        )
        data = self._llm.analyze_json(_LLM_SYSTEM_PROMPT, user_prompt)
        raw_items = data.get("contradictions", [])
        if not isinstance(raw_items, list):
            raise AIProviderError("LLM yanıtında 'contradictions' listesi bulunamadı.")

        findings: list[Finding] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            try:
                pair_index = int(item["pair_index"])
                pair = pairs[pair_index]
            except (KeyError, TypeError, ValueError, IndexError):
                continue
            raw_conf = item.get("confidence", 0.7)
            try:
                confidence = max(0.0, min(1.0, float(raw_conf)))
            except (TypeError, ValueError):
                confidence = 0.7
            title = str(item.get("title", "")).strip() or "Anlamsal çelişki tespit edildi"
            description = str(item.get("description", "")).strip() or (
                f"{pair.first.document_name} ve {pair.second.document_name} belgelerinde "
                "çelişkili ifade bulundu."
            )
            rationale = str(item.get("rationale", "")).strip() or "LLM anlamsal değerlendirmesi."
            recommendation = str(item.get("recommendation", "")).strip()
            findings.append(
                Finding(
                    finding_type=FindingType.SEMANTIC_CONTRADICTION,
                    title=title,
                    description=description,
                    risk_level=RiskLevel.HIGH if confidence >= 0.75 else RiskLevel.MEDIUM,
                    rationale=rationale,
                    confidence=confidence,
                    sources=[pair.first.source, pair.second.source],
                    recommendation=recommendation,
                    analysis_method="llm",
                    metadata={
                        "similarity": round(pair.similarity, 3),
                        "similarity_method": pair.similarity_method,
                    },
                )
            )
        return findings

    @staticmethod
    def _analyze_with_fallback(
        pairs: list[CandidatePair], *, method_label: str
    ) -> list[Finding]:
        findings: list[Finding] = []
        for pair in pairs:
            detected = _detect_fallback_contradiction(pair.first, pair.second)
            if detected is None:
                continue
            reason_title, reason_desc = detected
            confidence = round(min(0.85, max(0.55, 0.50 + pair.similarity * 0.45)), 2)
            findings.append(
                Finding(
                    finding_type=FindingType.SEMANTIC_CONTRADICTION,
                    title=f"{reason_title} ({pair.first.document_name} ↔ {pair.second.document_name})",
                    description=f"{reason_desc} | Benzerlik: {pair.similarity:.2f}",
                    risk_level=RiskLevel.MEDIUM,
                    rationale=(
                        "Çevrimdışı anlamsal analizde aynı konuya ilişkin karşıt ifade, "
                        "farklı oran veya farklı süre saptandı."
                    ),
                    confidence=confidence,
                    sources=[pair.first.source, pair.second.source],
                    recommendation="İlgili belge maddelerini yan yana kontrol edip tekilleştirin.",
                    analysis_method=method_label,
                    metadata={
                        "similarity": round(pair.similarity, 3),
                        "similarity_method": pair.similarity_method,
                        "fallback": True,
                    },
                )
            )
        return findings

    def analyze(self, documents: list[DocumentContent]) -> SemanticAnalysisResult:
        """Seçilen belgeler arasında anlamsal çelişki analizi yürütür."""
        statements = extract_statements(documents)
        candidates, used_embedding, embed_warning = self._find_candidate_pairs(statements)
        warnings = [embed_warning] if embed_warning else []

        if not candidates:
            method = "embedding" if used_embedding else "rule"
            provider = (
                self._embedding.provider_name if used_embedding else "none"
            )
            return SemanticAnalysisResult(
                findings=[],
                ai_used=used_embedding,
                provider_name=provider,
                analysis_method=method,
                candidate_pairs=0,
                fallback_used=bool(embed_warning),
                warning=" ".join(warnings),
            )

        if self._llm.is_available:
            try:
                findings = self._analyze_with_llm(candidates)
                method = "hybrid" if used_embedding else "llm"
                return SemanticAnalysisResult(
                    findings=findings,
                    ai_used=True,
                    provider_name=self._llm.provider_name,
                    analysis_method=method,
                    candidate_pairs=len(candidates),
                    fallback_used=bool(embed_warning),
                    warning=" ".join(warnings),
                )
            except Exception as exc:
                warnings.append(
                    f"LLM sağlayıcısı kullanılamadı, çevrimdışı analiz çalıştırıldı ({exc})."
                )
                fallback_method = "embedding" if used_embedding else "rule"
                findings = self._analyze_with_fallback(candidates, method_label=fallback_method)
                return SemanticAnalysisResult(
                    findings=findings,
                    ai_used=used_embedding,
                    provider_name=self._embedding.provider_name if used_embedding else "none",
                    analysis_method=fallback_method,
                    candidate_pairs=len(candidates),
                    fallback_used=True,
                    warning=" ".join(warnings),
                )

        fallback_method = "embedding" if used_embedding else "rule"
        findings = self._analyze_with_fallback(candidates, method_label=fallback_method)
        return SemanticAnalysisResult(
            findings=findings,
            ai_used=used_embedding,
            provider_name=self._embedding.provider_name if used_embedding else "none",
            analysis_method=fallback_method,
            candidate_pairs=len(candidates),
            fallback_used=not used_embedding or bool(embed_warning),
            warning=" ".join(warnings),
        )
