"""FastAPI server for the OVO Rescue executive CRM dashboard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from ovo_rescue.analyzer import analyze_deal, generate_draft_variant
from ovo_rescue.dataset import load_deals, parse_raw_thread_text
from ovo_rescue.schemas import ArenaOutput, DealThread, RescueTone

DealActionStatus = Literal["open", "rescued", "snoozed", "archived"]

DEALS_PATH = Path("data/deals.json")
ANSWERS_PATH = Path("arena/answers.json")
EVAL_PATH = Path("arena/eval_report.json")
STATUS_PATH = Path("data/deal_status.json")
STATIC_DIR = Path(__file__).parent / "static"
STATIC_INDEX = STATIC_DIR / "index.html"

app = FastAPI(title="OVO Rescue", version="0.1.0")


class AnalyzeRequest(BaseModel):
    raw_text: str = Field(min_length=10)
    brand_name: str = "Unknown Brand"
    creator_name: str = "Maya Lin"
    min_rate_usd: float = Field(default=10_000.0, ge=0.0)
    offered_budget_usd: float | None = Field(default=None, ge=0.0)


class VariantRequest(BaseModel):
    tone: RescueTone


class StatusRequest(BaseModel):
    status: DealActionStatus


def _load_status_map(path: Path | None = None) -> dict[str, str]:
    target = STATUS_PATH if path is None else path
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_status_map(status_map: dict[str, str], path: Path | None = None) -> None:
    target = STATUS_PATH if path is None else path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(status_map, indent=2, ensure_ascii=False), encoding="utf-8")


def _load_deals_map(path: Path = DEALS_PATH) -> dict[str, DealThread]:
    if not path.exists():
        return {}
    return {d.deal_id: d for d in load_deals(path)}


def _load_arena(path: Path = ANSWERS_PATH) -> ArenaOutput | None:
    if not path.exists():
        return None
    return ArenaOutput.model_validate_json(path.read_text(encoding="utf-8"))


def _load_eval(path: Path = EVAL_PATH) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@app.get("/", response_class=HTMLResponse)
def index() -> FileResponse:
    if not STATIC_INDEX.exists():
        raise HTTPException(status_code=500, detail="Dashboard UI file not found")
    return FileResponse(STATIC_INDEX)


@app.get("/manifest.webmanifest")
def web_manifest() -> FileResponse:
    path = STATIC_DIR / "manifest.webmanifest"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Manifest not found")
    return FileResponse(path, media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker() -> FileResponse:
    path = STATIC_DIR / "sw.js"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Service worker not found")
    return FileResponse(path, media_type="application/javascript")


@app.get("/icon.svg")
def app_icon() -> FileResponse:
    path = STATIC_DIR / "icon.svg"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Icon not found")
    return FileResponse(path, media_type="image/svg+xml")


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    arena = _load_arena()
    if arena is None:
        return {
            "provider": "unconfigured",
            "model": "none",
            "generated_at": None,
            "kpis": {
                "revenue_at_risk_usd": 0.0,
                "total_pipeline_usd": 0.0,
                "total_deals": 0,
                "stalled_count": 0,
                "critical_high_count": 0,
                "avg_rescue_prob": 0.0,
            },
            "eval_report": _load_eval(),
            "deals": [],
        }

    deals_map = _load_deals_map()
    status_map = _load_status_map()

    rows: list[dict[str, Any]] = []
    stalled_probs: list[float] = []
    critical_high_count = 0
    revenue_at_risk_open = 0.0
    stalled_open_count = 0

    for ans in arena.answers:
        deal_status = status_map.get(ans.deal_id, "open")
        if ans.is_stalled and deal_status not in ("rescued", "archived"):
            stalled_open_count += 1
            revenue_at_risk_open += ans.estimated_deal_value_usd
            stalled_probs.append(ans.rescue_probability)
            if ans.severity in ("critical", "high"):
                critical_high_count += 1

        thread = deals_map.get(ans.deal_id)
        rows.append(
            {
                "deal_id": ans.deal_id,
                "status": deal_status,
                "analysis": ans.model_dump(),
                "deal": thread.model_dump() if thread else None,
            }
        )

    rows.sort(
        key=lambda r: (
            1 if r["analysis"]["is_stalled"] and r["status"] not in ("rescued", "archived") else 0,
            r["analysis"]["deterministic_signals"]["urgency_score"],
            r["analysis"]["estimated_deal_value_usd"],
        ),
        reverse=True,
    )

    avg_prob = round(sum(stalled_probs) / len(stalled_probs), 3) if stalled_probs else 0.0

    return {
        "provider": arena.provider,
        "model": arena.model,
        "generated_at": arena.generated_at,
        "kpis": {
            "revenue_at_risk_usd": round(revenue_at_risk_open, 2),
            "total_pipeline_usd": arena.summary.total_pipeline_usd,
            "total_deals": arena.summary.total_deals,
            "stalled_count": stalled_open_count,
            "critical_high_count": critical_high_count,
            "avg_rescue_prob": avg_prob,
        },
        "eval_report": _load_eval(),
        "deals": rows,
    }


@app.post("/api/analyze")
def analyze_live_thread(req: AnalyzeRequest) -> dict[str, Any]:
    deal = parse_raw_thread_text(
        req.raw_text,
        deal_id="LIVE-THREAD",
        brand_name=req.brand_name.strip() or "Unknown Brand",
        creator_name=req.creator_name.strip() or "Creator",
        min_rate_usd=req.min_rate_usd,
        offered_budget_usd=req.offered_budget_usd,
    )
    try:
        analysis = analyze_deal(deal, use_cache=False)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM analysis failed: {exc}") from exc
    return {"deal": deal.model_dump(), "analysis": analysis.model_dump()}


@app.post("/api/deals/{deal_id}/variant")
def create_draft_variant(deal_id: str, req: VariantRequest) -> dict[str, Any]:
    arena = _load_arena()
    if arena is None:
        raise HTTPException(status_code=404, detail="arena/answers.json not found")
    analysis = next((a for a in arena.answers if a.deal_id == deal_id), None)
    if analysis is None:
        raise HTTPException(status_code=404, detail=f"Deal {deal_id} not found")
    deal = _load_deals_map().get(deal_id)
    if deal is None:
        raise HTTPException(status_code=404, detail=f"Deal thread {deal_id} not found")
    try:
        variant = generate_draft_variant(deal, analysis, req.tone, use_cache=False)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Draft variant failed: {exc}") from exc
    return variant.model_dump()


@app.post("/api/deals/{deal_id}/status")
def update_deal_status(deal_id: str, req: StatusRequest) -> dict[str, str]:
    status_map = _load_status_map()
    status_map[deal_id] = req.status
    _save_status_map(status_map)
    return {"deal_id": deal_id, "status": req.status}
