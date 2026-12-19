"""Core unit and API tests for OVO Rescue."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from ovo_rescue import server
from ovo_rescue.analyzer import analyze_deal
from ovo_rescue.dataset import build_synthetic_dataset, load_deals
from ovo_rescue.evaluator import evaluate_answers
from ovo_rescue.llm import LLMResult, extract_json_object
from ovo_rescue.schemas import (
    ArenaOutput,
    ArenaSummary,
    CreatorProfile,
    DealThread,
    EmailMessage,
    GroundTruthEntry,
)
from ovo_rescue.signals import extract_signals


def _make_deal(
    *,
    body: str,
    sender_email: str = "alex@brand.test",
    last_ts: str = "2026-12-10T12:00:00Z",
    as_of: str = "2026-12-19T12:00:00Z",
    offered_budget: float | None = 10_000.0,
    min_rate: float = 10_000.0,
    brand_name: str = "TestBrand",
) -> DealThread:
    return DealThread(
        deal_id="T-001",
        brand_name=brand_name,
        campaign_title="Test Campaign",
        creator=CreatorProfile(name="Maya Lin", min_rate_usd=min_rate),
        offered_budget_usd=offered_budget,
        as_of=as_of,
        messages=[
            EmailMessage(
                sender_name="Alex",
                sender_email=sender_email,
                sender_role="brand",
                timestamp=last_ts,
                subject="Partnership",
                body=body,
            )
        ],
    )


def test_extract_signals_timing_rate_and_red_flags() -> None:
    deal = _make_deal(
        body=(
            "We need paid usage in perpetuity with Spark Ads whitelisting, "
            "12 months exclusivity, Net 90 payment terms, and unlimited revisions."
        ),
        offered_budget=7_500.0,
        min_rate=10_000.0,
    )
    sig = extract_signals(deal)
    assert sig.days_since_last_message == 9.0
    assert sig.rate_card_gap_pct == 25.0
    assert set(sig.detected_red_flags) == {
        "perpetual_usage_rights",
        "unpaid_paid_ads_whitelisting",
        "broad_exclusivity",
        "slow_payment_terms",
        "unlimited_revisions",
    }
    assert sig.urgency_score >= 60


def test_extract_signals_scam_and_healthy_urgency_zero() -> None:
    scam = _make_deal(
        brand_name="Gymshark",
        sender_email="gymshark.vip@gmail.com",
        body="Pay only shipping ($89) and message on Telegram to verify your payment.",
    )
    scam_sig = extract_signals(scam)
    assert len(scam_sig.scam_indicators) >= 2
    assert scam_sig.urgency_score == 0

    healthy = _make_deal(
        body="Contract signed, excited to kick off shooting next week!",
        last_ts="2026-12-18T18:00:00Z",
        as_of="2026-12-19T12:00:00Z",
        offered_budget=12_000.0,
        min_rate=10_000.0,
    )
    healthy_sig = extract_signals(healthy)
    assert healthy_sig.days_since_last_message == 0.8
    assert healthy_sig.detected_red_flags == []
    assert healthy_sig.urgency_score == 0


def test_load_deals_structured_and_generic_jsonl(tmp_path: Path) -> None:
    deals, _ = build_synthetic_dataset()
    structured = tmp_path / "deals.json"
    structured.write_text(json.dumps([d.model_dump() for d in deals[:2]]), encoding="utf-8")
    loaded = load_deals(structured)
    assert len(loaded) == 2
    assert loaded[0].deal_id == "OV-001"

    generic_jsonl = tmp_path / "unseen.jsonl"
    row = {
        "thread_id": "X-99",
        "brand": "Acme Hydration",
        "budget": "$14,500",
        "creator": "Devon Brooks",
        "emails": [
            {
                "from": "sam@acme.test",
                "role": "brand",
                "date": "2026-12-10T10:00:00Z",
                "body": "Need Net 60 terms.",
            }
        ],
    }
    generic_jsonl.write_text(json.dumps(row) + "\n", encoding="utf-8")
    loaded_generic = load_deals(generic_jsonl)
    assert len(loaded_generic) == 1
    assert loaded_generic[0].deal_id == "X-99"
    assert loaded_generic[0].offered_budget_usd == 14500.0
    assert loaded_generic[0].messages[0].sender_role == "brand"


def test_extract_json_object_strips_think_and_fences() -> None:
    raw = '<think>let me analyze this carefully</think>\n```json\n{"status": "ok", "score": 42}\n```'
    assert extract_json_object(raw) == {"status": "ok", "score": 42}


def test_analyze_deal_with_pydantic_repair_retry() -> None:
    deal = _make_deal(body="Still waiting on legal to approve Net 60 terms.")
    bad_first = LLMResult(
        data={"is_stalled": "maybe", "stall_category": "invalid_cat"},
        raw_text="{}",
        provider="adaption_ai",
        model="qwen3.5-397b",
        latency_ms=100,
    )
    good_second = LLMResult(
        data={
            "is_stalled": True,
            "stall_category": "payment_contract_terms_blocker",
            "severity": "high",
            "waiting_on": "brand",
            "estimated_deal_value_usd": 10000.0,
            "root_cause_summary": "Net 60 terms blocked by legal review.",
            "evidence_quotes": ["Still waiting on legal to approve Net 60 terms."],
            "contract_red_flags": [],
            "rescue_probability": 0.72,
            "recommended_action": "Propose 50% upfront / Net 30 split.",
            "next_step_owner": "talent_manager",
            "suggested_follow_up_timing": "Send today",
            "draft_reply_subject": "Re: Partnership",
            "draft_reply_body": "Hi Alex, quick thought on payment terms...",
            "alternative_angle": "Offer Net 45 with upfront deposit.",
            "confidence": 0.88,
            "ai_reasoning": "Deterministic Net 60 flag confirms payment blocker.",
        },
        raw_text="{}",
        provider="adaption_ai",
        model="qwen3.5-397b",
        latency_ms=150,
    )
    with patch("ovo_rescue.analyzer.chat_json", side_effect=[bad_first, good_second]) as mock_chat:
        res = analyze_deal(deal, use_cache=False)

    assert mock_chat.call_count == 2
    assert res.stall_category == "payment_contract_terms_blocker"
    # Deterministic flag must be merged even when LLM returned []
    assert "slow_payment_terms" in res.contract_red_flags
    assert res.latency_ms == 250


def test_evaluate_answers_metrics() -> None:
    deal = _make_deal(body="Waiting on legal for Net 60.")
    with patch("ovo_rescue.analyzer.chat_json") as mock_chat:
        mock_chat.return_value = LLMResult(
            data={
                "is_stalled": True,
                "stall_category": "payment_contract_terms_blocker",
                "severity": "high",
                "waiting_on": "brand",
                "estimated_deal_value_usd": 10000.0,
                "root_cause_summary": "Blocked on Net 60.",
                "evidence_quotes": ["Net 60"],
                "contract_red_flags": ["slow_payment_terms"],
                "rescue_probability": 0.7,
                "recommended_action": "Propose Net 30.",
                "next_step_owner": "talent_manager",
                "suggested_follow_up_timing": "Send today",
                "draft_reply_subject": "Re: Partnership",
                "draft_reply_body": "Hello!",
                "alternative_angle": "Net 45.",
                "confidence": 0.9,
                "ai_reasoning": "Payment terms issue.",
            },
            raw_text="{}",
            provider="adaption_ai",
            model="qwen3.5-397b",
            latency_ms=200,
        )
        ans = analyze_deal(deal, use_cache=False)

    arena = ArenaOutput(
        generated_at="2026-12-19T12:00:00Z",
        provider="adaption_ai",
        model="qwen3.5-397b",
        summary=ArenaSummary(
            total_deals=1,
            stalled_deals=1,
            active_healthy_deals=0,
            walk_away_or_scam_deals=0,
            total_pipeline_usd=10000.0,
            revenue_at_risk_usd=10000.0,
            counts_by_category={"payment_contract_terms_blocker": 1},
            counts_by_severity={"high": 1},
        ),
        answers=[ans],
    )
    truth = [
        GroundTruthEntry(
            deal_id="T-001",
            is_stalled=True,
            stall_category="payment_contract_terms_blocker",
            waiting_on="brand",
        )
    ]
    report = evaluate_answers(arena, truth)
    assert report["total_cases"] == 1
    assert report["stalled_binary_accuracy"] == 1.0
    assert report["category_accuracy"] == 1.0
    assert report["waiting_on_accuracy"] == 1.0
    assert report["mismatches"] == []


def test_fastapi_endpoints(tmp_path: Path, monkeypatch) -> None:
    tmp_status = tmp_path / "status.json"
    monkeypatch.setattr(server, "STATUS_PATH", tmp_status)

    client = TestClient(server.app)
    r_index = client.get("/")
    assert r_index.status_code == 200
    assert "OVO Rescue" in r_index.text

    assert client.get("/manifest.webmanifest").status_code == 200
    assert client.get("/sw.js").status_code == 200
    assert client.get("/icon.svg").status_code == 200

    r_dash = client.get("/api/dashboard")
    assert r_dash.status_code == 200
    body = r_dash.json()
    assert "kpis" in body and "deals" in body

    r_status = client.post("/api/deals/OV-001/status", json={"status": "rescued"})
    assert r_status.status_code == 200
    assert r_status.json() == {"deal_id": "OV-001", "status": "rescued"}
    assert json.loads(tmp_status.read_text(encoding="utf-8"))["OV-001"] == "rescued"

    fake_analysis = {
        "deal_id": "LIVE-THREAD",
        "brand_name": "NovaFit",
        "creator_name": "Maya Lin",
        "is_stalled": True,
        "stall_category": "usage_rights_exclusivity_friction",
        "severity": "high",
        "waiting_on": "brand",
        "estimated_deal_value_usd": 13500.0,
        "days_since_last_message": 10.0,
        "root_cause_summary": "Perpetual usage friction.",
        "evidence_quotes": ["perpetual"],
        "contract_red_flags": ["perpetual_usage_rights"],
        "rescue_probability": 0.75,
        "recommended_action": "Price paid usage separately.",
        "next_step_owner": "talent_manager",
        "suggested_follow_up_timing": "Send today",
        "draft_reply_subject": "Re: NovaFit",
        "draft_reply_body": "Draft body",
        "alternative_angle": "30-day organic only",
        "confidence": 0.9,
        "deterministic_signals": {
            "days_since_last_message": 10.0,
            "message_count": 1,
            "last_sender_role": "brand",
            "rate_card_gap_pct": -12.5,
            "detected_red_flags": ["perpetual_usage_rights"],
            "scam_indicators": [],
            "urgency_score": 62,
        },
        "ai_reasoning": "Perpetual usage exceeds standard terms.",
        "provider_used": "adaption_ai",
        "model_used": "qwen3.5-397b",
        "latency_ms": 120,
    }
    with patch("ovo_rescue.server.analyze_deal") as mock_analyze:
        from ovo_rescue.schemas import RescueAnalysis

        mock_analyze.return_value = RescueAnalysis.model_validate(fake_analysis)
        r_live = client.post(
            "/api/analyze",
            json={
                "raw_text": "From: Sarah <sarah@novafit.test>\nDate: 2026-12-09\n\nWe need perpetual usage.",
                "brand_name": "NovaFit",
                "creator_name": "Maya Lin",
                "min_rate_usd": 12000,
                "offered_budget_usd": 13500,
            },
        )
    assert r_live.status_code == 200
    assert r_live.json()["analysis"]["stall_category"] == "usage_rights_exclusivity_friction"
