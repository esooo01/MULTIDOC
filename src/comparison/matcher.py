"""Belgeler arası bilgi eşleştirme (kural tabanlı)."""

from __future__ import annotations

from dataclasses import dataclass

from src.models.entity import ExtractedEntity
from src.models.enums import EntityType


@dataclass
class MatchRow:
    """Tek bir bilginin hangi belgelerde geçtiği."""

    entity_type: EntityType
    value: str
    found_in: dict[str, list[ExtractedEntity]]  # belge id -> bulunan kayıtlar

    @property
    def document_count(self) -> int:
        return len(self.found_in)


def _key(entity: ExtractedEntity) -> str:
    """Büyük/küçük harf, Türkçe i ve boşluk farklarını yok sayar."""
    value = entity.normalized_value.replace("İ", "i").replace("I", "ı").lower()
    if entity.entity_type == EntityType.ORGANIZATION:
        return value.replace(" ", "")
    return " ".join(value.split())


def match_entities(entities_by_document: dict[str, list[ExtractedEntity]]) -> list[MatchRow]:
    """Aynı tür ve değerdeki bilgileri birleştirir; en yaygın olanlar önce gelir."""
    rows: dict[tuple[EntityType, str], MatchRow] = {}
    for document_id, entities in entities_by_document.items():
        for entity in entities:
            row = rows.setdefault(
                (entity.entity_type, _key(entity)),
                MatchRow(entity.entity_type, entity.normalized_value, {}),
            )
            row.found_in.setdefault(document_id, []).append(entity)
    return sorted(
        rows.values(),
        key=lambda r: (-r.document_count, r.entity_type.value, r.value),
    )
