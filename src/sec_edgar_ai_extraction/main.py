from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import logging
from pathlib import Path
import re

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - depends on local environment
    def load_dotenv() -> bool:
        return False

from .config import DEFAULT_DB_PATH, DEFAULT_FORMS, DEFAULT_MAX_CHARS, DEFAULT_OUTPUT_DIR, KNOWN_COMPANIES

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class PipelineOptions:
    ticker: str = "NFLX"
    cik: str | None = None
    forms: list[str] | None = None
    max_chars: int = DEFAULT_MAX_CHARS
    output_dir: Path = DEFAULT_OUTPUT_DIR
    db_path: Path = DEFAULT_DB_PATH
    save_db: bool = False
    save_output: bool = True
    model: str | None = None

    def normalized_forms(self) -> list[str]:
        return self.forms or list(DEFAULT_FORMS)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SEC EDGAR AI extraction demo")
    parser.add_argument("--ticker", default="NFLX", help="Ticker symbol to fetch. Defaults to NFLX.")
    parser.add_argument("--cik", help="CIK override. If omitted, known ticker mapping is used.")
    parser.add_argument(
        "--forms",
        nargs="+",
        default=list(DEFAULT_FORMS),
        help="Form types to consider, in priority set form. Defaults to 10-K 10-Q.",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=DEFAULT_MAX_CHARS,
        help="Maximum number of filing text characters sent to the LLM.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for JSON outputs.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="SQLite path used when --save-db is enabled.",
    )
    parser.add_argument(
        "--save-db",
        action="store_true",
        help="Persist the extraction result into SQLite.",
    )
    parser.add_argument(
        "--model",
        help="OpenAI model name. Defaults to OPENAI_MODEL from the environment.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity.",
    )
    return parser


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def resolve_company(ticker: str, cik_override: str | None) -> tuple[str, str, str]:
    ticker = ticker.upper()
    if cik_override:
        return ticker, cik_override.zfill(10), ticker

    if ticker not in KNOWN_COMPANIES:
        supported = ", ".join(sorted(KNOWN_COMPANIES))
        raise ValueError(
            f"Ticker {ticker} is not in the built-in mapping. "
            f"Use --cik or choose one of: {supported}"
        )
    company = KNOWN_COMPANIES[ticker]
    return ticker, company["cik"], company["name"]


def slugify_filename_component(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9]+", "_", value)
    return value.strip("_")


def save_output(output_dir: Path, payload: dict) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    filename = (
        f"{slugify_filename_component(payload['company'])}_"
        f"{slugify_filename_component(payload['form_type'])}_"
        f"{payload['filing_date']}.json"
    )
    destination = output_dir / filename
    destination.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    LOGGER.info("Saved JSON output to %s", destination)
    return destination


def extract_filing(options: PipelineOptions) -> dict:
    from .ai_extractor import AIExtractor
    from .database import SQLiteStore
    from .edgar_client import EdgarClient
    from .parser import FilingParser

    _, cik, company_name = resolve_company(options.ticker, options.cik)

    client = EdgarClient()
    parser = FilingParser()
    extractor = AIExtractor(model=options.model)

    filing = client.get_latest_filing(cik=cik, form_types=options.normalized_forms())
    filing.company_name = company_name
    filing_html = client.download_text(filing.source_url)
    full_text = parser.html_to_text(filing_html)
    filing_text = parser.limit_text(full_text, max_chars=options.max_chars)
    result = extractor.extract(filing, filing_text, full_text=full_text)

    payload = result.to_dict()
    if options.save_output:
        save_output(options.output_dir, payload)

    if options.save_db:
        store = SQLiteStore(options.db_path)
        store.initialize()
        store.save(result)

    return payload


def run_pipeline(args: argparse.Namespace) -> dict:
    options = PipelineOptions(
        ticker=args.ticker,
        cik=args.cik,
        forms=args.forms,
        max_chars=args.max_chars,
        output_dir=args.output_dir,
        db_path=args.db_path,
        save_db=args.save_db,
        save_output=True,
        model=args.model,
    )
    return extract_filing(options)


def main() -> int:
    load_dotenv()
    parser = build_arg_parser()
    args = parser.parse_args()
    configure_logging(args.log_level)

    try:
        payload = run_pipeline(args)
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Pipeline failed: %s", exc)
        return 1

    print(json.dumps(payload, indent=2, ensure_ascii=True))
    return 0
