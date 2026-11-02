# Marketing AI

An AI-powered social media marketing agent with a Typer CLI. It generates multi-variation
marketing posts with Gemini, manages brands / products / campaigns in SQLite, and runs an
APScheduler-based campaign lifecycle engine.

## Features

- **AI content generation** — up to 5 post variations per request, adapted to platform,
  audience, tone, language and campaign goal.
- **Strict factual grounding** — the prompt forbids inventing specs, discounts, prices,
  warranties or expiry dates. Missing information is omitted, never assumed.
- **Approval workflow** — posts move through `Pending` → `Approved` / `Rejected`. Editing a
  post resets it to `Pending` and pauses any active campaign that uses it.
- **Campaign lifecycle** — `Draft` → `Active` → `Completed` / `Paused` / `Cancelled`.
  A campaign cannot be activated until every linked post is approved.
- **Dynamic scheduler** — re-syncs against the database every 30 seconds, so schedule edits
  are picked up without a restart. Timezone-aware (`Africa/Cairo`).
- **Resilient Gemini client** — exponential-backoff retry on 5xx server errors.

## Project structure

```
main.py                  CLI entry point (all Typer commands)
ai/
  gemini_client.py       Gemini API wrapper with retry logic
  content_generator.py   Prompt construction
core/
  scheduler.py           APScheduler campaign lifecycle engine
config/
  settings.py            Environment configuration
storage/
  database.py            SQLite schema, migrations and queries
platforms/               Publishing adapters (planned)
cli/                     Command modules (planned refactor)
tests/
```

## Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env     # then fill in GEMINI_API_KEY
```

### Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | Yes | Google Gemini API key |
| `GEMINI_MODEL` | No | Defaults to `gemini-3.5-flash-lite` |
| `FACEBOOK_ACCESS_TOKEN` | No | Reserved for the publishing layer |
| `FACEBOOK_PAGE_ID` | No | Reserved for the publishing layer |

The SQLite database is created automatically at `storage/marketing.db` on first run.

## Usage

```bash
python main.py --help
```

### Brands & products

```bash
python main.py add-brand
python main.py list-brands
python main.py add-product
python main.py list-products
```

### Content generation

```bash
python main.py generate --product-id 1 --platform LinkedIn \
    --audience "IT Professionals" --tone Professional \
    --language English --goal Engagement --variations 3
```

### Review workflow

```bash
python main.py list-pending
python main.py edit-post        # opens $EDITOR, resets status to Pending
python main.py approve-post
python main.py reject-post
python main.py list-posts
python main.py delete-post <post_id>
```

### Campaigns

```bash
python main.py add-campaign \
    --start-date 2026-11-10 --start-time 09:00 \
    --end-date 2026-11-20 --end-time 18:00

python main.py link-post
python main.py list-campaigns
python main.py campaign-details <campaign_id>
python main.py edit-campaign <campaign_id>
python main.py campaign-dashboard <campaign_id>
python main.py set-campaign-status
python main.py resume-campaign
```

Campaign scheduling requires **all four** values (`start-date`, `start-time`, `end-date`,
`end-time`) or none at all.

### Scheduler

```bash
python main.py run-scheduler
```

Runs in the foreground and activates / completes campaigns based on their schedule.

## Tests

```bash
pytest
```

> **Note:** `tests/test_scheduler.py` is fully mocked and runs offline.
> `tests/test_gemini.py` and `tests/test_content_generator.py` call the live Gemini API and
> require a valid `GEMINI_API_KEY` plus network access.

To run only the offline tests:

```bash
pytest tests/test_scheduler.py
```

## Roadmap

- [ ] Split `main.py` into modules under `cli/`
- [ ] Return rows as `sqlite3.Row` / dataclasses instead of positional tuples
- [ ] Store each generated variation as its own post row
- [ ] Implement the publishing layer in `platforms/` (Facebook / Meta)
- [ ] Add test coverage for `storage/database.py`
- [ ] Enable SQLite WAL mode for concurrent scheduler + CLI access

## License

Private — all rights reserved.

