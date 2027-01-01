"""Seçilen belgeleri karşılaştırır ve analiz oturumunu kaydeder."""

from __future__ import annotations

from src.ai.semantic import SemanticAnalysisResult, SemanticAnalyzer
from src.comparison.matcher import MatchRow, match_entities
from src.core.exceptions import AppError
from src.database.repositories import (
    AnalysisRunRepository,
    DocumentRequirementRepository,
    FindingRepository,
    MissingItemRepository,
)
from src.detection.rules import DocumentContent, Issue, detect_issues
from src.interfaces.ai_provider import BaseEmbeddingProvider, BaseLLMProvider
from src.models.analysis import AnalysisRun, Finding
from src.models.document import utc_now_iso
from src.models.enums import AnalysisStatus
from src.services.archive_service import ArchiveService

MIN_DOCUMENTS = 2
MAX_DOCUMENTS = 10


class ComparisonService:
    def __init__(
        self,
        *,
        archive_service: ArchiveService,
        analysis_repo: AnalysisRunRepository,
        finding_repo: FindingRepository | None = None,
        missing_item_repo: MissingItemRepository | None = None,
        requirement_repo: DocumentRequirementRepository | None = None,
        llm_provider: BaseLLMProvider | None = None,
        embedding_provider: BaseEmbeddingProvider | None = None,
    ) -> None:
        self._archive = archive_service
        self._runs = analysis_repo
        self._findings = finding_repo
        # Eksik belge denetimi henüz bu iki depoyu kullanmıyor.
        self._missing_items = missing_item_repo
        self._requirements = requirement_repo
        self._analyzer = SemanticAnalyzer(
            llm_provider=llm_provider, embedding_provider=embedding_provider
        )

    def analyze_semantic(self, document_ids: list[str]) -> SemanticAnalysisResult:
        """Anlamsal çelişkileri arar; analiz oturumunu ve bulguları kaydeder."""
        ids = self._check_ids(document_ids)
        result = self._analyzer.analyze([self._load(document_id) for document_id in ids])
        run = AnalysisRun(
            title=f"{len(ids)} belge anlamsal analizi",
            document_ids=ids,
            status=AnalysisStatus.COMPLETED,
            summary={
                "finding_count": len(result.findings),
                "method": result.analysis_method,
                "ai_used": result.ai_used,
            },
            completed_at=utc_now_iso(),
        )
        self._runs.add(run)
        if result.findings and self._findings:
            self._findings.add_many(run.id, result.findings)
        return result

    def load_documents(self, document_ids: list[str], minimum: int = MIN_DOCUMENTS) -> list[DocumentContent]:
        """Seçilen belgelerin içeriğini yükler; eksik bilgi çıkarımlarını tamamlar."""
        ids = self._check_ids(document_ids, minimum)
        for document_id in ids:
            if not self._archive.get_entities(document_id):
                self._archive.extract_entities(document_id)
        return [self._load(document_id) for document_id in ids]

    def semantic_findings(self, documents: list[DocumentContent]) -> list[Finding]:
        """Risk ve rapor için anlamsal bulgular; belge dışarı gönderilmez.

        Yapay zekâ yalnızca kullanıcı "Anlamsal Analiz" düğmesine bastığında çalışır.
        """
        return SemanticAnalyzer().analyze(documents).findings

    def _load(self, document_id: str) -> DocumentContent:
        return DocumentContent(
            name=self._archive.get_record(document_id).original_filename,
            pages=self._archive.get_content(document_id),
            entities=self._archive.get_entities(document_id),
            document_id=document_id,
        )

    @staticmethod
    def _check_ids(document_ids: list[str], minimum: int = MIN_DOCUMENTS) -> list[str]:
        ids = list(dict.fromkeys(document_ids))
        if not minimum <= len(ids) <= MAX_DOCUMENTS:
            raise AppError(f"{minimum}-{MAX_DOCUMENTS} arasında belge seçin.")
        return ids

    def detect(self, document_ids: list[str]) -> list[Issue]:
        ids = list(dict.fromkeys(document_ids))
        self.compare(ids)  # sayı sınırını denetler, eksik çıkarımları tamamlar
        documents = [self._load(document_id) for document_id in ids]
        return detect_issues(documents)

    def compare(self, document_ids: list[str]) -> list[MatchRow]:
        ids = self._check_ids(document_ids)

        entities = {}
        for document_id in ids:
            found = self._archive.get_entities(document_id)
            if not found:
                self._archive.extract_entities(document_id)
                found = self._archive.get_entities(document_id)
            entities[document_id] = found

        rows = match_entities(entities)
        self._runs.add(
            AnalysisRun(
                title=f"{len(ids)} belge karşılaştırması",
                document_ids=ids,
                status=AnalysisStatus.COMPLETED,
                summary={
                    "value_count": len(rows),
                    "shared_count": sum(1 for r in rows if r.document_count > 1),
                },
                completed_at=utc_now_iso(),
            )
        )
        return rows
