# SEC EDGAR AI Extraction

A small end-to-end demo project that pulls a recent SEC filing for Netflix, cleans the filing content, runs an extraction prompt, and returns structured JSON.

The project is meant to showcase a practical AI + data pipeline:

- SEC EDGAR ingestion
- HTML parsing and text cleanup
- LLM-based information extraction
- optional SQLite persistence
- CLI and API usage

It is intentionally lightweight and easy to read. The goal is a solid working prototype, not a heavy framework setup.

## What it does

For `NFLX`, the pipeline:

1. Fetches the latest `10-K` or `10-Q` from the SEC submissions API
2. Builds the filing document URL from SEC metadata
3. Downloads the filing HTML from SEC archives
4. Extracts clean text with BeautifulSoup
5. Trims the content before sending it to the model
6. Extracts:
   - company name
   - filing type
   - revenue
   - key risk factors
   - business summary
7. Returns structured JSON
8. Optionally saves the result to SQLite

If `OPENAI_API_KEY` is not set, the project still runs using a mock extraction fallback so the full pipeline remains demoable.

## Project structure

```text
.
├── api/
│   └── index.py
├── src/
│   └── sec_edgar_ai_extraction/
│       ├── ai_extractor.py
│       ├── config.py
│       ├── database.py
│       ├── edgar_client.py
│       ├── main.py
│       ├── models.py
│       └── parser.py
├── main.py
├── requirements.txt
├── vercel.json
└── README.md
```

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then update `.env`:

```env
OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-4o-mini
SEC_USER_AGENT=sec-edgar-ai-extraction-demo/1.0 your-email@example.com
```

Notes:

- `OPENAI_API_KEY` is optional
- `OPENAI_MODEL` is optional and defaults to `gpt-4o-mini`
- `SEC_USER_AGENT` should identify your app or contact email for SEC requests

## Run from the CLI

Default run:

```bash
python3.11 main.py --ticker NFLX
```

Save the result to SQLite as well:

```bash
python3.11 main.py --ticker NFLX --save-db
```

Use a custom CIK or reduce the text size:

```bash
python3.11 main.py --ticker NFLX --cik 0001065280 --max-chars 12000
```

## Run as an API

Start the local API:

```bash
uvicorn api.index:app --reload
```

Example request:

```bash
curl -X POST http://127.0.0.1:8000/extract \
  -H "Content-Type: application/json" \
  -d '{"ticker":"NFLX"}'
```

Available routes:

- `GET /`
- `GET /health`
- `POST /extract`

Example request body:

```json
{
  "ticker": "NFLX",
  "cik": "0001065280",
  "forms": ["10-K", "10-Q"],
  "max_chars": 12000,
  "save_db": false,
  "model": "gpt-4o-mini"
}
```

## Example output

```json
{
  "company": "Netflix, Inc.",
  "form_type": "10-Q",
  "filing_date": "2026-04-17",
  "revenue": "$12,250",
  "risks": [
    "There have been no material changes from the risk factors previously disclosed under the heading \"Risk Factors\" in the Company's Annual Report on Form 10-K for the year ended December 31, 2025."
  ],
  "summary": "We operate our business globally and transact in multiple currencies.",
  "source_url": "https://www.sec.gov/Archives/edgar/data/1065280/000106528026000138/nflx-20260331.htm",
  "extraction_mode": "openai",
  "model": "gpt-4o-mini"
}
```

## Vercel deployment

This repository can be deployed on Vercel using the `Python` preset.

Environment variables to set in Vercel:

- `OPENAI_API_KEY` optional, enables real LLM extraction
- `OPENAI_MODEL` optional
- `SEC_USER_AGENT` recommended

Routes after deployment:

- `/`
- `/health`
- `/extract`

Notes:

- The Vercel entrypoint is `api/index.py`
- `vercel.json` rewrites incoming routes to the API function
- File output and SQLite storage are ephemeral on Vercel
- For durable storage, use a hosted database or object store

## Implementation notes

- SEC ingestion uses `https://data.sec.gov/submissions/CIK##########.json`
- Filing HTML is cleaned with BeautifulSoup
- Retry logic is enabled for SEC requests
- SQLite persistence is keyed by `source_url`
- Logging is included throughout the pipeline

## Why this project exists

This is a demo project for showing practical AI engineering skills in one compact workflow:

- external data ingestion
- document processing
- prompt-based structured extraction
- modular Python design
- lightweight deployment support
