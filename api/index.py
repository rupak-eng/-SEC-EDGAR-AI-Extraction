from __future__ import annotations

import logging
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"

if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from sec_edgar_ai_extraction.main import PipelineOptions, configure_logging, extract_filing

configure_logging("INFO")
LOGGER = logging.getLogger(__name__)

app = FastAPI(
    title="SEC EDGAR AI Extraction API",
    description="Fetch a SEC filing, parse it, and return structured JSON extraction.",
    version="1.0.0",
)


class ExtractionRequest(BaseModel):
    ticker: str = Field(default="NFLX", description="Ticker symbol, defaults to NFLX.")
    cik: str | None = Field(default=None, description="Optional CIK override.")
    forms: list[str] = Field(default_factory=lambda: ["10-K", "10-Q"])
    max_chars: int = Field(default=12000, ge=1000, le=100000)
    save_db: bool = Field(
        default=False,
        description="Optional SQLite write. On Vercel this is ephemeral because /tmp is not durable.",
    )
    model: str | None = Field(default=None, description="Optional OpenAI model override.")


@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "SEC EDGAR AI Extraction API is running.",
        "usage": "POST /extract with JSON body like {\"ticker\": \"NFLX\"}",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/extract")
def extract(request: ExtractionRequest) -> dict:
    try:
        payload = extract_filing(
            PipelineOptions(
                ticker=request.ticker,
                cik=request.cik,
                forms=request.forms,
                max_chars=request.max_chars,
                save_db=request.save_db,
                save_output=False,
                model=request.model,
            )
        )
        return payload
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Extraction failed: %s", exc)
        raise HTTPException(status_code=500, detail="Extraction failed.") from exc

