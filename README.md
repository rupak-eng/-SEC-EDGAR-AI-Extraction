# SEC EDGAR AI Extraction

Lightweight end-to-end Python demo that fetches a Netflix SEC filing from EDGAR, parses the filing HTML, sends the text to an LLM, and saves structured JSON output.

## What it does

1. Fetches the latest `10-K` or `10-Q` filing for Netflix (`NFLX`, `CIK 0001065280`) from the public SEC JSON endpoints.
2. Builds the filing document URL from SEC archive metadata.
3. Downloads and parses the filing HTML with BeautifulSoup.
4. Trims the filing text to a configurable size for LLM input.
5. Extracts:
   - company name
   - filing type
   - revenue
   - key risk factors
   - business summary
6. Saves the result as JSON.
7. Optionally stores the same payload in SQLite.

If `OPENAI_API_KEY` is not set, the project still runs in mock mode with simple regex and section-based extraction heuristics.

## Project structure

```text
sec_edgar_ai_extraction/
├── main.py
├── README.md
├── requirements.txt
└── src/sec_edgar_ai_extraction/
    ├── ai_extractor.py
    ├── config.py
    ├── database.py
    ├── edgar_client.py
    ├── main.py
    ├── models.py
    └── parser.py
```

## Setup

```bash
cd "/Users/rupak/Documents/New project/sec_edgar_ai_extraction"
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Update `.env`:

```env
OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-4o-mini
SEC_USER_AGENT=sec-edgar-ai-extraction-demo/1.0 your-email@example.com
```

Notes:

- `OPENAI_API_KEY` is optional. Without it, the pipeline uses mock extraction mode.
- `SEC_USER_AGENT` should identify you or your app. SEC recommends a descriptive user agent for automated requests.

## Run

Default run:

```bash
python3.11 main.py --ticker NFLX
```

Save to SQLite too:

```bash
python3.11 main.py --ticker NFLX --save-db
```

Use a custom CIK or limit the text further:

```bash
python3.11 main.py --ticker NFLX --cik 0001065280 --max-chars 12000
```

## Output example

```json
{
  "company": "Netflix, Inc.",
  "form_type": "10-K",
  "filing_date": "2025-01-25",
  "revenue": "$33.7 billion",
  "risks": [
    "Competition in streaming entertainment may reduce subscriber growth.",
    "Content production delays can affect release schedules and retention."
  ],
  "summary": "Netflix is a global entertainment service that offers TV series, films, and games across a wide range of devices.",
  "source_url": "https://www.sec.gov/Archives/edgar/data/1065280/...",
  "extraction_mode": "openai",
  "model": "gpt-4o-mini"
}
```

## Implementation notes

- SEC ingestion uses `https://data.sec.gov/submissions/CIK##########.json`
- Filing HTML is downloaded from the SEC archives site and cleaned with BeautifulSoup
- Retry logic is enabled for SEC and filing downloads
- SQLite writes are idempotent by `source_url`
- Logging is enabled throughout the pipeline for observability

## Demo-friendly behavior

This project is intentionally simple and readable:

- minimal dependencies
- no framework overhead
- clean module split
- OpenAI fallback behavior when no key is available
