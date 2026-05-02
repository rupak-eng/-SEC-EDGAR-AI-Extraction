from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(slots=True)
class FilingMetadata:
    company_name: str
    cik: str
    filing_date: str
    form_type: str
    accession_number: str
    primary_document: str
    source_url: str


@dataclass(slots=True)
class ExtractionResult:
    company: str
    form_type: str
    filing_date: str
    revenue: str | None
    risks: list[str]
    summary: str
    source_url: str
    extraction_mode: str
    model: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

