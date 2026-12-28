"""Kural tabanlı risk derecelendirme ve yüzde risk puanı hesabı."""

from __future__ import annotations

from collections import Counter

from src.detection.rules import CALCULATION, MISSING, Issue
from src.models.analysis import RiskAssessment
from src.models.enums import RiskLevel

POINTS = {RiskLevel.LOW: 5, RiskLevel.MEDIUM: 15, RiskLevel.HIGH: 30, RiskLevel.CRITICAL: 50}


def rate_issue(issue: Issue) -> tuple[RiskLevel, str]:
    """Bir sorunun düzeyini ve bu düzeyin gerekçesini döndürür."""
    title = issue.title.replace("İ", "i").replace("I", "ı").lower()
    if issue.category == CALCULATION:
        return RiskLevel.CRITICAL, "Belgenin kendi toplamı tutmuyor."
    if "sözleşme numaraları" in title:
        return RiskLevel.CRITICAL, "Belgeler farklı sözleşmelere ait olabilir."
    if "IBAN" in issue.title:
        return RiskLevel.CRITICAL, "Ödeme yanlış hesaba gidebilir."
    if issue.category == MISSING:
        if "belge numarası" in title:
            return RiskLevel.MEDIUM, "Belge numarası olmadan belge izlenemez."
        return RiskLevel.LOW, "Bilgi eksik; elle kontrol yeterli olabilir."
    if any(word in title for word in ("tutar", "bedel", "fiyat")):
        return RiskLevel.HIGH, "Parasal değerler belgeler arasında uyuşmuyor."
    return RiskLevel.MEDIUM, "Değerler belgeler arasında uyuşmuyor."


def assess(levels: list[RiskLevel]) -> RiskAssessment:
    """Genel düzey en ağır bulgununkidir; her sorun kalan payın bir kısmını doldurur."""
    remaining = 1.0
    for level in levels:
        remaining *= 1 - POINTS[level] / 100
    score = round(100 * (1 - remaining), 1)
    overall = max(levels, key=lambda level: level.severity_weight, default=RiskLevel.LOW)
    counts = Counter(level.value for level in levels)
    summary = f"{len(levels)} sorun bulundu." if levels else "Kurallara göre sorun bulunamadı."
    return RiskAssessment(
        overall_level=overall, risk_score=score, counts_by_level=dict(counts), summary=summary
    )


def decide(levels: list[RiskLevel]) -> tuple[str, str]:
    """Bulgulardan karar etiketi ve rengi üretir."""
    if RiskLevel.CRITICAL in levels:
        return "Onaylanmamalı", "#DC2626"
    if RiskLevel.HIGH in levels or RiskLevel.MEDIUM in levels:
        return "Kontrol gerekli", "#D97706"
    return "Onaylanabilir", "#059669"
