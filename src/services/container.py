"""Uygulama bağımlılıklarını (DI) tek merkezden kuran konteyner."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from src.ai import build_embedding_provider, build_llm_provider
from src.core.config import AppConfig
from src.core.logger import setup_logging
from src.database.connection import DatabaseManager
from src.database.repositories import (
    AnalysisRunRepository,
    DocumentRepository,
    DocumentRequirementRepository,
    FindingRepository,
    MissingItemRepository,
    ReportRepository,
)
from src.database.schema import initialize_database
from src.interfaces.ai_provider import (
    BaseEmbeddingProvider,
    BaseLLMProvider,
)
from src.services.archive_service import ArchiveService
from src.services.comparison_service import ComparisonService
from src.services.dashboard_service import DashboardService
from src.services.health_service import HealthService
from src.services.risk_service import RiskService


@dataclass
class ApplicationContainer:
    """Tüm uygulama servislerine ve kaynaklarına tek giriş noktası."""

    config: AppConfig
    logger: logging.Logger
    db_manager: DatabaseManager
    document_repo: DocumentRepository
    analysis_repo: AnalysisRunRepository
    report_repo: ReportRepository
    finding_repo: FindingRepository
    missing_item_repo: MissingItemRepository
    requirement_repo: DocumentRequirementRepository
    llm_provider: BaseLLMProvider
    embedding_provider: BaseEmbeddingProvider
    health_service: HealthService
    dashboard_service: DashboardService
    archive_service: ArchiveService
    comparison_service: ComparisonService
    risk_service: RiskService


def build_application(
    config: AppConfig | None = None,
    *,
    enable_console_logging: bool = True,
) -> ApplicationContainer:
    """Uygulama altyapısını güvenli sırayla başlatır."""
    cfg = config or AppConfig.from_env()
    cfg.ensure_directories()

    app_logger = setup_logging(
        cfg.logs_dir,
        level=cfg.log_level,
        enable_console=enable_console_logging,
    )
    app_logger.info("Uygulama başlatılıyor: %s (v%s, env=%s)", cfg.app_name, cfg.app_version, cfg.app_env)

    db_manager = DatabaseManager(cfg.database_path)
    schema_version = initialize_database(db_manager)
    app_logger.info("Veritabanı hazır: %s (şema v%s)", cfg.database_path, schema_version)

    document_repo = DocumentRepository(db_manager)
    analysis_repo = AnalysisRunRepository(db_manager)
    report_repo = ReportRepository(db_manager)
    finding_repo = FindingRepository(db_manager)
    missing_item_repo = MissingItemRepository(db_manager)
    requirement_repo = DocumentRequirementRepository(db_manager)

    llm_provider: BaseLLMProvider = build_llm_provider(cfg)
    embedding_provider: BaseEmbeddingProvider = build_embedding_provider(cfg)

    health_service = HealthService(
        config=cfg,
        db_manager=db_manager,
        document_repo=document_repo,
        analysis_repo=analysis_repo,
        report_repo=report_repo,
    )

    dashboard_service = DashboardService(db_manager=db_manager)

    archive_service = ArchiveService(config=cfg, db_manager=db_manager, document_repo=document_repo)

    comparison_service = ComparisonService(
        archive_service=archive_service,
        analysis_repo=analysis_repo,
        finding_repo=finding_repo,
        missing_item_repo=missing_item_repo,
        requirement_repo=requirement_repo,
        llm_provider=llm_provider,
        embedding_provider=embedding_provider,
    )

    risk_service = RiskService(
        db_manager=db_manager,
        comparison_service=comparison_service,
        analysis_repo=analysis_repo,
        finding_repo=finding_repo,
        missing_item_repo=missing_item_repo,
        requirement_repo=requirement_repo,
        document_repo=document_repo,
    )

    return ApplicationContainer(
        config=cfg,
        logger=app_logger,
        db_manager=db_manager,
        document_repo=document_repo,
        analysis_repo=analysis_repo,
        report_repo=report_repo,
        finding_repo=finding_repo,
        missing_item_repo=missing_item_repo,
        requirement_repo=requirement_repo,
        llm_provider=llm_provider,
        embedding_provider=embedding_provider,
        health_service=health_service,
        dashboard_service=dashboard_service,
        archive_service=archive_service,
        comparison_service=comparison_service,
        risk_service=risk_service,
    )
