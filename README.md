# OVO Rescue — Track 3: Rescue the Stalled Deal

**OVO Rescue** is a hybrid AI teammate for creator-economy talent managers (built for **OVO Hack 48 · Track 3**). It scans creator–brand email threads, diagnoses *whether* and *why* a deal stopped moving, surfaces contract red flags and scam signals, prioritizes **Revenue at Risk**, and drafts ready-to-send rescue plays powered by **Adaption AI** (`deepseek-v4.1-flash-1017` via the official `adaption` Python SDK) plus deterministic Python guardrails.

---

## Why Track 3 Matters

In creator management (fitness, activewear, beauty, wellness, fashion), deals rarely die in one email — they stall quietly over **perpetual usage rights**, **unpaid Spark Ads / whitelisting**, **broad exclusivity**, **budget vs. scope gaps**, **internal brand legal/PO queues**, **creator bottlenecks**, or **Net 60/90 payment terms**. Every unrescued stalled thread is real revenue leaking out of the pipeline.

---

## Quickstart

Requires **Python 3.13** and **[uv](https://docs.astral.sh/uv/)**.

```bash
# 1. Install dependencies into a managed Python 3.13 virtualenv
uv sync --python 3.13 --extra dev

# 2. Configure your Adaption AI API key
cp .env.example .env
# Edit .env and set ADAPTION_API_KEY="pt_live_..." (adaption_labs_api_key also supported)

# 3. Verify Adaption AI connection & available models
uv run ovo-rescue check-api

# 4. Generate the synthetic OVO Talent dataset (24 deals across 8 classes)
uv run ovo-rescue generate-data

# 5. Run the hybrid AI pipeline to produce arena/answers.json
uv run ovo-rescue arena --input data/deals.json --output arena/answers.json

# 6. Evaluate arena/answers.json against data/ground_truth.json
uv run ovo-rescue eval

# 7. Launch the executive CRM dashboard
uv run ovo-rescue serve --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser to triage the prioritized rescue queue, inspect **What Python Rules Caught vs. What Adaption AI Reasoned**, switch rescue draft tones live (`Gentle Nudge`, `Scope Trade-off`, `Polite Breakup`), or paste any unseen email thread via **+ Analyze Live Thread**.

---

## Architecture: What Python Rules Did vs. What Adaption AI Did

OVO Rescue keeps deterministic facts in Python and reasoning/drafting in the LLM so managers can audit every recommendation:

| Layer | Responsibility | Implementation |
|---|---|---|
| **Deterministic Signals (Python)** | Exact days silent, message count, last sender role, rate-card gap %, regex detection of contract red flags (`perpetual_usage_rights`, `unpaid_paid_ads_whitelisting`, `broad_exclusivity`, `slow_payment_terms`, `unlimited_revisions`), scam indicators (free domains, typosquats, upfront shipping/fees, Telegram/crypto pressure, verification phishing), and 0–100 urgency score | [`src/ovo_rescue/signals.py`](src/ovo_rescue/signals.py) |
| **Reasoning & Drafting (Adaption AI)** | Multi-email root-cause diagnosis across 8 classes, verbatim evidence quote extraction, `waiting_on` attribution, rescue probability & confidence scoring, recommended next step, Plan B angle, and tailored ready-to-send rescue email (plus 3 live tone variants) | [`src/ovo_rescue/analyzer.py`](src/ovo_rescue/analyzer.py) via [`src/ovo_rescue/llm.py`](src/ovo_rescue/llm.py) |
| **Reliability & Schema Safety** | Pydantic v2 validation, `<think>` / code-fence JSON extraction, automatic JSON parse retry, 1-shot Pydantic validation repair retry, SHA-256 disk cache (`.cache/llm_cache.json`), and mandatory merging of deterministic red flags so rule catches are never dropped | [`src/ovo_rescue/schemas.py`](src/ovo_rescue/schemas.py), [`src/ovo_rescue/llm.py`](src/ovo_rescue/llm.py) |
| **Executive CRM Dashboard** | High-contrast single-file UI (zero build step) with KPI cards, category/owner filters, split transparency view, editable draft + clipboard copy, persisted deal status (`open`/`rescued`/`snoozed`/`archived`), and live unseen-thread analyzer modal | [`src/ovo_rescue/server.py`](src/ovo_rescue/server.py), [`src/ovo_rescue/static/index.html`](src/ovo_rescue/static/index.html) |

```text
data/deals.json (or unseen JSON/JSONL)
        │
        ▼
  signals.py  ──► deterministic metrics, red flags, scam markers, urgency (0–100)
        │
        ▼
  analyzer.py ──► Adaption AI Responses API (deepseek-v4.1-flash-1017) + Pydantic repair
        │
        ├──► arena/answers.json     (structured Track 3 submission output)
        ├──► arena/eval_report.json (accuracy, Macro F1, latency, mismatches)
        └──► FastAPI CRM dashboard  (http://127.0.0.1:8000)
```

---

## Benchmark Results (`arena/eval_report.json`)

Evaluated on our curated 24-deal synthetic dataset (`data/deals.json` — 3 threads per class across all 8 categories, `$267,700` revenue at risk across 18 stalled deals):

| Metric | Result |
|---|---|
| Provider / Model | `adaption_ai / deepseek-v4.1-flash-1017` |
| Cases Evaluated | 24 (18 stalled, 3 active healthy, 3 walk-away/scam) |
| Schema Valid Rate | **100.0%** |
| Stalled Binary Accuracy / F1 | **100.0% / 1.000** |
| Stall Category Accuracy / Macro F1 | **100.0% / 1.000** |
| `waiting_on` Attribution Accuracy | **100.0%** |
| Avg LLM Latency | 11,894 ms |
| Mismatches | **0** |

> **Honest note on benchmark scope:** Organizers confirmed there was no official starter kit or official `arena/answers.json` schema for this edition. These metrics measure performance on our own synthetic 24-deal benchmark (`data/deals.json`), designed to mirror realistic OVO Talent negotiations and edge cases. The CLI accepts unseen external JSON/JSONL datasets directly.

### Model Selection Benchmark (Adaption AI Hosted Models)

Before running the full 24-deal Arena pipeline, we probed latency and JSON compliance across Adaption AI's hosted models:

- `deepseek-v4.1-flash-1017` (**selected**): ~1.5s short probe / ~11.9s full multi-email structured JSON with reasoning
- `gemma-4-31b-it`: ~0.95s (no separate reasoning block)
- `qwen4-35b-a3b`: ~3.1s (reasoning + JSON)
- `glm-5.3-flash`: ~9.1s (reasoning consumed token budget on default cap)
- `qwen3.5-397b`: 52s–180s per full deal thread (too slow for interactive live demos)

You can override the model at any time with `ADAPTION_MODEL=<model-id>` in `.env`.

---

## `arena/answers.json` Schema & Unseen Dataset Support

Because no official Arena schema was released, `arena/answers.json` uses a clean, versioned (`1.0.0`) Pydantic v2 schema containing:

- Top-level metadata: `schema_version`, `track`, `generated_at`, `provider`, `model`, `summary` (`total_deals`, `stalled_deals`, `active_healthy_deals`, `walk_away_or_scam_deals`, `total_pipeline_usd`, `revenue_at_risk_usd`, `counts_by_category`, `counts_by_severity`).
- `answers[]` per deal: `deal_id`, `brand_name`, `creator_name`, `is_stalled`, `stall_category` (8 classes), `severity`, `waiting_on`, `estimated_deal_value_usd`, `days_since_last_message`, `root_cause_summary`, `evidence_quotes`, `contract_red_flags`, `rescue_probability`, `recommended_action`, `next_step_owner`, `suggested_follow_up_timing`, `draft_reply_subject`, `draft_reply_body`, `alternative_angle`, `confidence`, `deterministic_signals`, `ai_reasoning`, `provider_used`, `model_used`, `latency_ms`.

The loader in `src/ovo_rescue/dataset.py` accepts both our structured `DealThread` JSON and generic unseen JSON/JSONL files (`id`/`thread_id`, `brand`, `budget`, `emails`/`messages` or single `body`), normalizing them automatically:

```bash
uv run ovo-rescue arena --input path/to/unseen_emails.jsonl --output arena/unseen_answers.json --no-cache
```

---

## Running Tests

```bash
uv run pytest -v
```

Covers deterministic signal extraction (timing, rate-card gap, all 5 contract red flags, scam detection, healthy urgency=0), structured + generic JSONL loading, `<think>`/fence JSON stripping, mocked Pydantic repair retry, evaluation metric calculation, and FastAPI endpoint tests (`/` , `/api/dashboard`, `/api/deals/{id}/status`, `/api/analyze`).

---

## Disclosures (For Devpost)

- **Synthetic Data:** 100% of creator names, brand names, `@*.test` emails, and deal figures in `data/deals.json` are synthetic. No private messages, real emails, or personal phone numbers are included.
- **AI Tools Used:**
  - **Runtime AI:** Adaption AI Python SDK (`adaption>=0.16.0`, Responses API, model `deepseek-v4.1-flash-1017`). Optional OpenAI-compatible fallbacks (Groq, Google AI Studio, OpenRouter) are wired in `src/ovo_rescue/llm.py` but were not needed for the final Arena run.
  - **Development Assistance:** Built during the 36-hour OVO Hack 48 window with AI coding assistant support (Antigravity / Gemini) for scaffolding, implementation, tests, and documentation.
- **Reused Code:** None (greenfield project written during the event window; standard open-source libraries declared in `pyproject.toml`).
