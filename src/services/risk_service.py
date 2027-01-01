"""Tutarsızlık, eksik bilgi ve anlamsal bulgulardan risk analizi üretir."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from src.database.connection import DatabaseManager
from src.database.repositories import (
    AnalysisRunRepository,
    FindingRepository,
    MissingItemRepository,
)
from src.detection.rules import MISSING, detect_issues
from src.models.analysis import AnalysisRun, Finding, MissingItem, RiskAssessment
from src.models.document import utc_now_iso
from src.models.enums import AnalysisStatus, FindingType, RiskLevel
from src.risk.scorer import assess, rate_issue
from src.services.comparison_service import ComparisonService


@dataclass
class RiskRow:
    level: RiskLevel
    title: str
    details: str
    rationale: str


class RiskService:
    def __init__(
        self,
        *,
        db_manager: DatabaseManager,
        comparison_service: ComparisonService,
        analysis_repo: AnalysisRunRepository,
        finding_repo: FindingRepository,
        missing_item_repo: MissingItemRepository,
        requirement_repo=None,
        document_repo=None,
    ) -> None:
        self._requirements = requirement_repo
        self._documents = document_repo
        self._db = db_manager
        self._comparison = comparison_service
        self._runs = analysis_repo
        self._findings = finding_repo
        self._missing = missing_item_repo

    def analyze(self, document_ids: list[str], template: str | None = None) -> tuple[RiskAssessment, list[RiskRow]]:
        documents = self._comparison.load_documents(document_ids, minimum=1)
        rows: list[RiskRow] = []
        findings: list[Finding] = []
        missing: list[MissingItem] = []

        for issue in detect_issues(documents):
            level, rationale = rate_issue(issue)
            rows.append(RiskRow(level, issue.title, issue.details, rationale))
            if issue.category == MISSING:
                missing.append(
                    MissingItem("info", issue.title, issue.details, level, rationale)
                )
            else:
                findings.append(
                    Finding(
                        finding_type=FindingType.INCONSISTENCY,
                        title=issue.title,
                        description=issue.details,
                        risk_level=level,
                        rationale=rationale,
                        confidence=0.9,
                    )
                )

        for document in documents:
            if not any(page.text.strip() or page.tables for page in document.pages):
                title = f"{document.name}: içerik okunamadı"
                rationale = "Okunmayan belge denetlenmiş sayılmaz."
                details = "Belgede metin ya da tablo bulunamadı."
                rows.append(RiskRow(RiskLevel.MEDIUM, title, details, rationale))
                missing.append(MissingItem("info", title, details, RiskLevel.MEDIUM, rationale))

        for finding in self._comparison.semantic_findings(documents):
            details = " / ".join(f"{s.document_name}: {s.excerpt}" for s in finding.sources)
            rows.append(RiskRow(finding.risk_level, finding.title, details, finding.rationale))
            findings.append(finding)

        for title, details in self.missing_required(document_ids, template):
            rationale = "Zorunlu belge olmadan dosya tamamlanmış sayılmaz."
            rows.append(RiskRow(RiskLevel.HIGH, title, details, rationale))
            missing.append(MissingItem("document", title, details, RiskLevel.HIGH, rationale))

        assessment = assess([row.level for row in rows])
        self._save([d.document_id for d in documents], assessment, findings, missing)
        rows.sort(key=lambda row: -row.level.severity_weight)
        return assessment, rows

    def missing_required(self, document_ids: list[str], template: str | None) -> list[tuple[str, str]]:
        """Şablonun zorunlu tuttuğu ama seçimde olmayan belge türleri."""
        if not template or not self._requirements:
            return []
        present = {self._documents.get_by_id(i).doc_type for i in document_ids}
        return [
            (f"Zorunlu belge eksik: {t.label_tr}", f"'{template}' şablonu bu belgeyi zorunlu tutuyor.")
            for t in self._requirements.list_mandatory_map(profile_name=template)
            if t not in present
        ]

    def _save(self, ids, assessment, findings, missing) -> None:
        # Aynı belgeler yeniden analiz edilirse eski kayıt silinir; panel şişmez.
        key = sha256(",".join(sorted(ids)).encode()).hexdigest()[:8]
        title = f"Risk analizi ({len(ids)} belge) #{key}"
        with self._db.connection() as conn:
            # Raporu olan oturumlar korunur; silinirse rapor geçmişi de silinirdi.
            conn.execute(
                "DELETE FROM analysis_runs WHERE title = ? "
                "AND id NOT IN (SELECT analysis_run_id FROM reports);",
                (title,),
            )
        run = AnalysisRun(
            title=title,
            document_ids=ids,
            status=AnalysisStatus.COMPLETED,
            summary={"score": assessment.risk_score, "level": assessment.overall_level.value},
            completed_at=utc_now_iso(),
        )
        self._runs.add(run)
        self.last_run_id = run.id
        self._findings.add_many(run.id, findings)
        self._missing.add_many(run.id, missing)
