from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover - depends on local environment
    OpenAI = None

from .config import DEFAULT_OPENAI_MODEL
from .models import ExtractionResult, FilingMetadata

LOGGER = logging.getLogger(__name__)

SYSTEM_PROMPT = """You extract structured information from SEC filings.
Return valid JSON only.
Use the schema:
{
  "company": string,
  "form_type": string,
  "revenue": string or null,
  "risks": [string],
  "summary": string
}
If a field is unavailable, use null for revenue and an empty list for risks.
Do not wrap the JSON in markdown fences."""


class AIExtractor:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or DEFAULT_OPENAI_MODEL
        if self.api_key and OpenAI is None:
            LOGGER.warning("openai package is not installed, using mock extraction mode")
        self.client = OpenAI(api_key=self.api_key) if self.api_key and OpenAI is not None else None

    def extract(
        self,
        filing: FilingMetadata,
        filing_text: str,
        full_text: str | None = None,
    ) -> ExtractionResult:
        if self.client is None:
            LOGGER.warning("OPENAI_API_KEY not found, using mock extraction mode")
            payload = self._mock_extract(filing, full_text or filing_text)
            extraction_mode = "mock"
            model = "mock-parser"
        else:
            try:
                payload = self._extract_with_openai(filing, filing_text)
                extraction_mode = "openai"
                model = self.model
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception("OpenAI extraction failed, falling back to mock mode: %s", exc)
                payload = self._mock_extract(filing, filing_text)
                extraction_mode = "mock_fallback"
                model = "mock-parser"

        normalized = self._normalize_payload(payload, filing)
        return ExtractionResult(
            company=normalized["company"],
            form_type=normalized["form_type"],
            filing_date=filing.filing_date,
            revenue=normalized["revenue"],
            risks=normalized["risks"],
            summary=normalized["summary"],
            source_url=filing.source_url,
            extraction_mode=extraction_mode,
            model=model,
        )

    def _extract_with_openai(self, filing: FilingMetadata, filing_text: str) -> dict[str, Any]:
        prompt = f"""Extract the following from the SEC filing:

* Company Name
* Filing Type
* Revenue (if available)
* Key Risk Factors (bullet points)
* Business Summary (short paragraph)

Return output strictly in JSON format.

Filing metadata:
- Company name: {filing.company_name}
- Filing type: {filing.form_type}
- Filing date: {filing.filing_date}
- Source URL: {filing.source_url}

Filing text:
{filing_text}
"""
        response = self.client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            text={"format": {"type": "json_object"}},
        )
        output_text = response.output_text
        LOGGER.info("Received OpenAI response with %s characters", len(output_text))
        return json.loads(output_text)

    def _normalize_payload(
        self,
        payload: dict[str, Any],
        filing: FilingMetadata,
    ) -> dict[str, Any]:
        company = str(payload.get("company") or filing.company_name).strip()
        form_type = str(payload.get("form_type") or filing.form_type).strip()
        revenue_value = payload.get("revenue")
        revenue = str(revenue_value).strip() if revenue_value not in (None, "") else None

        risks = payload.get("risks") or []
        if not isinstance(risks, list):
            risks = [str(risks)]
        normalized_risks = [str(item).strip() for item in risks if str(item).strip()]

        summary = str(payload.get("summary") or "").strip()
        if not summary:
            summary = "Summary not available."

        return {
            "company": company,
            "form_type": form_type,
            "revenue": revenue,
            "risks": normalized_risks,
            "summary": summary,
        }

    def _mock_extract(self, filing: FilingMetadata, filing_text: str) -> dict[str, Any]:
        return {
            "company": filing.company_name,
            "form_type": filing.form_type,
            "revenue": self._extract_revenue(filing_text),
            "risks": self._extract_risks(filing_text),
            "summary": self._extract_business_summary(filing_text),
        }

    @staticmethod
    def _extract_revenue(text: str) -> str | None:
        candidates: list[tuple[int, str]] = []
        for line in text.splitlines():
            normalized = " ".join(line.split())
            lowered = normalized.lower()
            if "revenue" not in lowered:
                continue
            if "deferred revenue" in lowered:
                continue
            money_matches = re.findall(r"\$\s*([\d,]+(?:\.\d+)?)", normalized)
            for match in money_matches:
                value = int(match.replace(",", "").split(".")[0])
                candidates.append((value, f"${match}"))
            numeric_matches = re.findall(r"\b([\d]{1,3}(?:,[\d]{3})+(?:\.\d+)?)\b", normalized)
            for match in numeric_matches:
                value = int(match.replace(",", "").split(".")[0])
                candidates.append((value, match))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    def _extract_risks(self, text: str) -> list[str]:
        section = self._extract_section_by_heading(
            text,
            start_markers=["item 1a risk factors", "risk factors"],
            end_markers=[
                "item 1b",
                "item 2",
                "unregistered sales of equity securities",
                "unresolved staff comments",
                "properties",
            ],
            take_last_match=True,
        )
        if not section:
            return []

        sentences = re.split(r"(?<=[.!?])\s+", section)
        cleaned: list[str] = []
        for sentence in sentences:
            sentence = " ".join(sentence.split())
            if len(sentence) < 60 or len(sentence) > 320:
                continue
            if sentence.lower().startswith(("risk factors", "item 1a")):
                continue
            if sum(char.isdigit() for char in sentence) > 12:
                continue
            if "$" in sentence:
                continue
            if sentence not in cleaned:
                cleaned.append(sentence)
            if len(cleaned) == 5:
                break
        return cleaned

    def _extract_business_summary(self, text: str) -> str:
        section = self._extract_section_by_heading(
            text,
            start_markers=["item 1 business", "business"],
            end_markers=["item 1a", "risk factors", "item 2", "properties"],
            take_last_match=True,
        )
        if not section:
            section = self._extract_section_by_heading(
                text,
                start_markers=[
                    "management's discussion and analysis of financial condition and results of operations",
                    "managements discussion and analysis of financial condition and results of operations",
                ],
                end_markers=[
                    "quantitative and qualitative disclosures about market risk",
                    "controls and procedures",
                    "part ii",
                ],
                take_last_match=True,
            )
        if not section:
            return "Mock mode could not derive a reliable business summary from the filing text."

        sentences = re.split(r"(?<=[.!?])\s+", section)
        selected: list[str] = []
        for sentence in sentences:
            sentence = " ".join(sentence.split())
            if len(sentence) < 40 or len(sentence) > 320:
                continue
            lowered = sentence.lower()
            if lowered.startswith(("business", "item 1", "management's discussion", "managements discussion")):
                continue
            if sentence.isupper():
                continue
            if sum(char.isdigit() for char in sentence) > 18:
                continue
            selected.append(sentence)
            if len(" ".join(selected)) >= 450 or len(selected) >= 3:
                break
        if selected:
            return " ".join(selected)
        return "Mock mode could not derive a reliable business summary from the filing text."

    def _extract_section_by_heading(
        self,
        text: str,
        start_markers: list[str],
        end_markers: list[str],
        take_last_match: bool = False,
    ) -> str:
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        normalized_lines = [self._normalize_heading(line) for line in lines]

        start_matches: list[int] = []
        for index, normalized in enumerate(normalized_lines):
            if any(marker in normalized for marker in start_markers):
                start_matches.append(index)
        if not start_matches:
            return ""

        start_index = start_matches[-1] if take_last_match else start_matches[0]
        end_index = len(lines)

        for index in range(start_index + 1, len(normalized_lines)):
            normalized = normalized_lines[index]
            if normalized.startswith("item ") and normalized not in start_markers:
                end_index = index
                break
            if any(marker in normalized for marker in end_markers):
                end_index = index
                break

        section_lines = lines[start_index:end_index]
        return "\n".join(section_lines)

    @staticmethod
    def _normalize_heading(text: str) -> str:
        normalized = text.lower()
        normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
        return " ".join(normalized.split())
