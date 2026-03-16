# Smart Grocery Optimizer

A FastAPI + Celery application that uses an **agentic LLM workflow** to generate budget-aware weekly meal plans with a downloadable shopping list and calendar export.

## How it works

The LLM acts as an orchestrator in a tool-calling loop:

1. The API receives a budget and user profile, enqueues a Celery task, and immediately returns a `task_id`
2. The Celery worker runs the **LLM agent loop**:
   - Agent calls `get_grocery_prices` to check real-time item costs
   - Agent calls `get_nutrition_data` to verify nutritional balance
   - Agent iterates, adjusting the plan until it fits the budget
   - Agent returns a validated 7-day meal plan JSON
3. A budget guard re-checks costs against the agent's chosen ingredients
4. Artifacts are generated: PDF shopping list, JSON data, ICS calendar

```
POST /optimize-grocery
        │
        ▼
  Celery Worker
        │
        ▼
   LLM Agent Loop ──► get_grocery_prices (tool)
        │        ◄──  prices
        │        ──► get_nutrition_data (tool)
        │        ◄──  nutrition facts
        │
        ▼ (final answer, no more tool calls)
   Budget Guard
        │
        ▼
   Generate PDF / ICS / JSON artifacts
```

## Prerequisites

- Python 3.12+
- Redis (broker + result backend)
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

## Setup

```bash
# Install dependencies
uv sync

# Copy and fill in environment variables
cp .env.example .env
```

### Environment variables

| Variable | Required | Description |
|---|---|---|
| `REDIS_URL` | Yes | Redis connection URL (default: `redis://localhost:6379/0`) |
| `OPENROUTER_API_KEY` | Yes* | OpenRouter API key for LLM access |
| `OPENROUTER_MODEL` | No | Model to use (default: `openai/gpt-4o-mini`) |
| `SERPAPI_KEY` | No | SerpApi key for live grocery prices |
| `EDAMAM_APP_ID` | No | Edamam app ID for nutrition data |
| `EDAMAM_APP_KEY` | No | Edamam app key for nutrition data |
| `ARTIFACTS_DIR` | No | Output directory for generated files (default: `./artifacts`) |
| `APP_URL` | No | Deployed app URL, used in API request headers (default: `http://localhost:8000`) |

> *Mock mode: if `OPENROUTER_API_KEY` is empty, a static mock meal plan is returned. If `SERPAPI_KEY` or Edamam keys are empty, mock prices/nutrition are used.

## Running

Start each in a separate terminal:

```bash
# Terminal 1 — Redis
brew services start redis        # macOS
# sudo systemctl start redis    # Linux

# Terminal 2 — API server
uv run uvicorn app.main:app --reload

# Terminal 3 — Celery worker
uv run celery -A app.tasks.celery_app worker --loglevel=info
```

## API

Interactive docs available at `http://localhost:8000/docs`

### `POST /optimize-grocery`

Enqueue a meal plan optimization task. Returns immediately with a `task_id`.

```json
{
  "budget": 100.00,
  "user_profile": {
    "diet": "omnivore",
    "servings": 2,
    "preferences": ["no-nuts"]
  }
}
```

`diet` options: `omnivore`, `vegetarian`, `vegan`, `keto`

**Response `202`:**
```json
{ "task_id": "uuid", "status": "queued" }
```

### `GET /status/{task_id}`

Poll task state: `PENDING` | `STARTED` | `SUCCESS` | `FAILURE`

```json
{
  "task_id": "uuid",
  "status": "SUCCESS",
  "result": {
    "total_cost": 87.43,
    "budget": 100.00
  }
}
```

### `GET /result/{task_id}/shopping-list`

Download the generated shopping list as PDF.

### `GET /result/{task_id}/meal-plan`

Download the 7-day meal plan as an ICS calendar file.

### `GET /result/{task_id}/json`

Return the full meal plan as JSON.

### `GET /health`

Returns `{"status": "ok"}`.

## Project structure

```
app/
├── main.py                  # FastAPI app, router registration
├── config.py                # Environment variable loading
├── tasks.py                 # Celery app and task definition
├── engine.py                # Pipeline orchestrator (agent → budget guard → artifacts)
├── integrations/
│   ├── llm.py               # LLM agent: tool definitions, tool-calling loop, schema validation
│   ├── scraper.py           # get_grocery_prices tool implementation (SerpApi / mock)
│   └── nutrition.py         # get_nutrition_data tool implementation (Edamam / mock)
├── outputs/
│   ├── pdf_gen.py           # PDF + JSON shopping list generation
│   └── calendar.py          # ICS calendar generation
└── routers/
    ├── optimize.py          # POST /optimize-grocery
    ├── tasks.py             # GET /status/{task_id}
    └── results.py           # GET /result/{task_id}/*
```
