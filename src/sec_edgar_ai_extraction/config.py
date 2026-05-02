from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
IS_VERCEL = os.getenv("VERCEL") == "1"

if IS_VERCEL:
    DEFAULT_OUTPUT_DIR = Path("/tmp/sec_edgar_ai_extraction/output")
    DEFAULT_DB_PATH = Path("/tmp/sec_edgar_ai_extraction/data/edgar_extractions.sqlite")
else:
    DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "output"
    DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "edgar_extractions.sqlite"

KNOWN_COMPANIES = {
    "NFLX": {
        "name": "Netflix, Inc.",
        "cik": "0001065280",
    }
}

DEFAULT_FORMS = ("10-K", "10-Q")
DEFAULT_MAX_CHARS = 20_000
DEFAULT_TIMEOUT = 30
DEFAULT_RETRIES = 3

# SEC requests should identify the caller. Override this in .env for real use.
DEFAULT_SEC_USER_AGENT = os.getenv(
    "SEC_USER_AGENT",
    "sec-edgar-ai-extraction-demo/1.0 contact@example.com",
)

DEFAULT_OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
