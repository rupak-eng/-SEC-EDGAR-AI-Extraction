from __future__ import annotations

import logging
from typing import Any, Iterable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import DEFAULT_RETRIES, DEFAULT_SEC_USER_AGENT, DEFAULT_TIMEOUT
from .models import FilingMetadata

LOGGER = logging.getLogger(__name__)

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
SUBMISSION_FILE_URL = "https://data.sec.gov/submissions/{name}"
ARCHIVES_BASE_URL = "https://www.sec.gov/Archives/edgar/data"


class EdgarClient:
    def __init__(
        self,
        user_agent: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
    ) -> None:
        self.timeout = timeout
        self.session = self._build_session(user_agent or DEFAULT_SEC_USER_AGENT, retries)

    def _build_session(self, user_agent: str, retries: int) -> requests.Session:
        retry_strategy = Retry(
            total=retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)

        session = requests.Session()
        session.mount("https://", adapter)
        session.headers.update(
            {
                "User-Agent": user_agent,
                "Accept-Encoding": "gzip, deflate",
            }
        )
        return session

    def get_company_submissions(self, cik: str) -> dict[str, Any]:
        cik_padded = str(cik).zfill(10)
        url = SUBMISSIONS_URL.format(cik=cik_padded)
        LOGGER.info("Fetching company submissions: %s", url)
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def get_json(self, url: str) -> dict[str, Any]:
        LOGGER.debug("Fetching JSON payload: %s", url)
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def download_text(self, url: str) -> str:
        LOGGER.info("Downloading filing document: %s", url)
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return response.text

    def get_latest_filing(
        self,
        cik: str,
        form_types: Iterable[str] = ("10-K", "10-Q"),
    ) -> FilingMetadata:
        submissions = self.get_company_submissions(cik)
        company_name = submissions.get("name", "Unknown Company")
        target_forms = set(form_types)

        records = self._extract_records_from_recent(submissions, company_name, cik)
        latest = self._pick_latest(records, target_forms)

        if latest is None:
            older_files = submissions.get("filings", {}).get("files", [])
            for file_info in older_files:
                name = file_info.get("name")
                if not name:
                    continue
                older_payload = self.get_json(SUBMISSION_FILE_URL.format(name=name))
                records = self._extract_records_from_payload(
                    older_payload,
                    company_name=company_name,
                    cik=cik,
                )
                latest = self._pick_latest(records, target_forms)
                if latest is not None:
                    break

        if latest is None:
            forms = ", ".join(sorted(target_forms))
            raise ValueError(f"No matching filings found for forms: {forms}")

        return latest

    def _extract_records_from_recent(
        self,
        submissions: dict[str, Any],
        company_name: str,
        cik: str,
    ) -> list[FilingMetadata]:
        recent = submissions.get("filings", {}).get("recent", {})
        return self._extract_records_from_payload(
            recent,
            company_name=company_name,
            cik=cik,
        )

    def _extract_records_from_payload(
        self,
        payload: dict[str, Any],
        company_name: str,
        cik: str,
    ) -> list[FilingMetadata]:
        forms = payload.get("form", [])
        filing_dates = payload.get("filingDate", [])
        accession_numbers = payload.get("accessionNumber", [])
        primary_documents = payload.get("primaryDocument", [])

        records: list[FilingMetadata] = []
        for form, filing_date, accession_number, primary_document in zip(
            forms,
            filing_dates,
            accession_numbers,
            primary_documents,
        ):
            if not primary_document:
                continue
            records.append(
                FilingMetadata(
                    company_name=company_name,
                    cik=str(cik).zfill(10),
                    filing_date=filing_date,
                    form_type=form,
                    accession_number=accession_number,
                    primary_document=primary_document,
                    source_url=self.build_filing_url(cik, accession_number, primary_document),
                )
            )
        LOGGER.debug("Built %s filing records", len(records))
        return records

    def _pick_latest(
        self,
        records: list[FilingMetadata],
        target_forms: set[str],
    ) -> FilingMetadata | None:
        candidates = [record for record in records if record.form_type in target_forms]
        if not candidates:
            return None
        candidates.sort(key=lambda item: item.filing_date, reverse=True)
        latest = candidates[0]
        LOGGER.info(
            "Selected latest filing %s dated %s",
            latest.form_type,
            latest.filing_date,
        )
        return latest

    @staticmethod
    def build_filing_url(cik: str, accession_number: str, primary_document: str) -> str:
        numeric_cik = str(int(cik))
        clean_accession = accession_number.replace("-", "")
        return f"{ARCHIVES_BASE_URL}/{numeric_cik}/{clean_accession}/{primary_document}"
