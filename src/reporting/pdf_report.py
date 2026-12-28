"""Risk analizi sonucunu ReportLab ile PDF raporuna dönüştürür."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.models.enums import RiskLevel

_LEVEL_COLORS = {
    RiskLevel.LOW: "#10B981",
    RiskLevel.MEDIUM: "#F59E0B",
    RiskLevel.HIGH: "#EA580C",
    RiskLevel.CRITICAL: "#DC2626",
}
_ADVICE = {
    RiskLevel.CRITICAL: "İşlemi onaylamadan önce ilgili belgeleri düzeltin.",
    RiskLevel.HIGH: "Doğru değeri teyit edip hatalı belgeyi güncelleyin.",
    RiskLevel.MEDIUM: "Belgeleri karşılaştırarak elle doğrulayın.",
    RiskLevel.LOW: "Eksik bilgiyi uygun olduğunda tamamlayın.",
}


def _register_fonts() -> None:
    # Türkçe karakterler için matplotlib ile gelen DejaVu yazı tipi kullanılır.
    folder = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    for name, file in (("TR", "DejaVuSans.ttf"), ("TR-Bold", "DejaVuSans-Bold.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(folder / file)))


def build_pdf(documents, assessment, rows) -> bytes:
    """documents: DocumentRecord listesi; rows: RiskRow listesi (en ağır üstte)."""
    _register_fonts()
    body = ParagraphStyle("body", fontName="TR", fontSize=9, leading=13)
    head = ParagraphStyle("head", parent=body, fontName="TR-Bold", fontSize=12, leading=16, spaceBefore=12, spaceAfter=6)
    title = ParagraphStyle("title", parent=head, fontSize=17, leading=22)

    def text(value, style=body):
        return Paragraph(escape(str(value)), style)

    def table(data, widths):
        result = Table(data, colWidths=widths, repeatRows=1)
        result.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECEDF8")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return result

    level = assessment.overall_level.label_tr if rows else "Yok"
    story = [
        text("MULTIDOC AI - Analiz Raporu", title),
        text(f"Oluşturulma: {datetime.now():%d.%m.%Y %H:%M} · Kural tabanlı analiz"),
        text("Genel Değerlendirme", head),
        text(f"Risk puanı: %{assessment.risk_score:.1f} · Genel düzey: {level} · Sorun sayısı: {len(rows)}"),
        text(assessment.summary),
        text("İncelenen Belgeler", head),
        table(
            [[text("Belge"), text("SHA-256")]]
            + [[text(d.original_filename), text(d.sha256)] for d in documents],
            [170, 350],
        ),
        text("Risk Dağılımı", head),
        table(
            [[text("Düzey"), text("Sorun sayısı")]]
            + [[text(lv.label_tr), text(sum(r.level == lv for r in rows))] for lv in _LEVEL_COLORS],
            [170, 100],
        ),
        text("Bulunan Sorunlar ve Öneriler", head),
    ]
    if not rows:
        story.append(text("Kurallara göre sorun bulunamadı."))
    for number, row in enumerate(rows, 1):
        color = _LEVEL_COLORS[row.level]
        story += [
            Paragraph(
                f'<font name="TR-Bold" color="{color}">{number}. [{escape(row.level.label_tr)}]</font> '
                f"{escape(str(row.title))}",
                body,
            ),
            text(f"Gerekçe: {row.rationale}"),
            text(f"Ayrıntı ve kaynak: {row.details}"),
            text(f"Öneri: {_ADVICE[row.level]}"),
            Spacer(1, 8),
        ]
    buffer = BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=36, rightMargin=36, title="Analiz Raporu").build(story)
    return buffer.getvalue()
