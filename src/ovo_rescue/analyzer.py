"""Hybrid Rescue Analyzer combining deterministic signals with Adaption AI reasoning."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ovo_rescue.llm import ProviderConfig, chat_json
from ovo_rescue.schemas import (
    ALL_STALL_CATEGORIES,
    ArenaOutput,
    ArenaSummary,
    DealThread,
    DraftVariantResponse,
    LLMDiagnosis,
    RescueAnalysis,
    RescueTone,
)
from ovo_rescue.signals import extract_signals

SYSTEM_PROMPT = """You are an expert senior AI talent manager assistant at OVO Talent (creator economy agency focused on fitness, activewear, wellness, beauty, and fashion on TikTok/Instagram).

Your job: inspect a creator-brand email thread alongside pre-computed deterministic signals, diagnose whether the deal is STALLED and EXACTLY WHY, identify who is holding the ball, and draft a crisp, high-converting rescue email ready for the talent manager to send.

STALL CATEGORY DEFINITIONS (choose EXACTLY one):
1. "usage_rights_exclusivity_friction": The primary blocker is licensing/usage rights or exclusivity scope — e.g., perpetual usage, unpaid Spark Ads/whitelisting/dark posting, OOH/retail buyouts, or overly broad/long category exclusivity.
2. "budget_scope_mismatch": The primary blocker is a gap between the offered budget and the deliverables or creator rate card (fee ceiling too low for requested content package, e.g., rate_card_gap_pct >= 15% or uncompensated extra production scope). Choose this category even if the brand went quiet after the talent manager countered the low budget.
3. "brand_approval_bottleneck": Deal economics are largely agreed, and the brand explicitly replied that internal stakeholders (legal, finance, procurement/PO, VP, compliance, PR) are holding up approval/signature/feedback.
4. "brand_ghosting_post_pitch": The talent manager sent a media kit, rate card, pitch deck, or creative concepts with NO major budget gap or contract-terms dispute raised, and the brand went silent with NO reply explaining why.
5. "creator_bottleneck": The brand is waiting on the creator for a draft video, W-9/shipping info, conflict check, talking points approval, or missed deadline.
6. "payment_contract_terms_blocker": The primary blocker is commercial contract mechanics — e.g., Net 60/Net 90 payment schedule, missing upfront deposit, kill-fee waiver, or unlimited revisions (NOT usage rights/exclusivity).
7. "active_healthy": The deal is moving normally on a recent timeline (typically < 2-3 days since last message) with no unresolved blocker. is_stalled MUST be false, waiting_on is "none" (or "talent_manager" only if it is a fresh brand intro awaiting first reply), severity is "none" or "low".
8. "walk_away_or_scam": Either an obvious influencer scam/impersonation (free email domain claiming major brand, upfront shipping/ambassador fee, Telegram/WhatsApp only, crypto/wire pressure, phishing link) OR an explicit brand cancellation/budget freeze with no active path forward. is_stalled MUST be false, waiting_on MUST be "none", next_step_owner MUST be "archive", rescue_probability <= 0.05.

RULES:
- Rely on deterministic signals provided (days silent, rate card gap, red flags, scam indicators) — do NOT contradict exact numbers.
- Copy 1-3 short VERBATIM evidence_quotes from the thread justifying your diagnosis.
- Write a realistic, concise, human-sounding draft_reply_body tailored to the exact deal context (avoid generic fluff; include concrete options/trade-offs like tiered usage pricing, reduced scope, PO timeline ask, or internal creator nudge).
- For walk_away_or_scam or active_healthy deals, still populate draft_reply_subject/body cleanly (e.g., polite close/archive note or brief confirmation).
- Respond with STRICTLY valid JSON matching the exact schema below — no prose outside JSON.

REQUIRED JSON KEYS:
{
  "is_stalled": boolean,
  "stall_category": one of """ + json.dumps(list(ALL_STALL_CATEGORIES)) + """,
  "severity": "critical" | "high" | "medium" | "low" | "none",
  "waiting_on": "brand" | "creator" | "talent_manager" | "none",
  "estimated_deal_value_usd": number,
  "root_cause_summary": string (1-2 crisp sentences),
  "evidence_quotes": [string, ...],
  "contract_red_flags": [string, ...],
  "rescue_probability": number between 0.0 and 1.0,
  "recommended_action": string (specific immediate action),
  "next_step_owner": "talent_manager" | "creator" | "archive",
  "suggested_follow_up_timing": string (e.g., "Send today", "Follow up in 48h", "Archive immediately"),
  "draft_reply_subject": string,
  "draft_reply_body": string,
  "alternative_angle": string (Plan B if first tactic fails),
  "confidence": number between 0.0 and 1.0,
  "ai_reasoning": string (2-3 concise sentences explaining the diagnosis and trade-off)
}"""


def _build_user_prompt(deal: DealThread, signals_dict: dict[str, Any]) -> str:
    sorted_msgs = sorted(deal.messages, key=lambda m: m.timestamp)
    thread_lines = []
    for idx, m in enumerate(sorted_msgs, start=1):
        thread_lines.append(
            f"[Message {idx} | {m.timestamp} | Role: {m.sender_role} | From: {m.sender_name} <{m.sender_email}>]\n"
            f"Subject: {m.subject}\n"
            f"{m.body}"
        )

    return (
        f"DEAL CONTEXT\n"
        f"- deal_id: {deal.deal_id}\n"
        f"- brand_name: {deal.brand_name}\n"
        f"- campaign_title: {deal.campaign_title}\n"
        f"- offered_budget_usd: {deal.offered_budget_usd}\n"
        f"- as_of_reference_time: {deal.as_of}\n\n"
        f"CREATOR PROFILE\n"
        f"- name: {deal.creator.name} ({deal.creator.handle})\n"
        f"- platform/niche: {deal.creator.platform} | {deal.creator.niche} | {deal.creator.followers:,} followers\n"
        f"- min_rate_usd: {deal.creator.min_rate_usd}\n"
        f"- standard_payment_terms: {deal.creator.standard_payment_terms}\n"
        f"- max_usage_days: {deal.creator.max_usage_days}\n\n"
        f"DETERMINISTIC SIGNALS (computed by Python rules)\n"
        f"{json.dumps(signals_dict, indent=2)}\n\n"
        f"CHRONOLOGICAL EMAIL THREAD\n"
        + "\n\n---\n\n".join(thread_lines)
        + "\n\nReturn the strict JSON diagnosis now."
    )


def analyze_deal(
    deal: DealThread,
    *,
    use_cache: bool = True,
    providers: list[ProviderConfig] | None = None,
) -> RescueAnalysis:
    """Run hybrid deterministic + Adaption AI analysis on a single DealThread."""
    signals = extract_signals(deal)
    user_prompt = _build_user_prompt(deal, signals.model_dump())

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    total_latency_ms = 0
    llm_res = chat_json(
        messages,
        temperature=0.1,
        max_tokens=6144,
        use_cache=use_cache,
        providers=providers,
    )
    total_latency_ms += llm_res.latency_ms

    try:
        diagnosis = LLMDiagnosis.model_validate(llm_res.data)
    except ValidationError as exc:
        # One automatic repair call passing the validation error
        repair_messages = messages + [
            {"role": "assistant", "content": json.dumps(llm_res.data)},
            {
                "role": "user",
                "content": (
                    "Your previous JSON failed schema validation:\n"
                    f"{exc}\n\n"
                    "Fix the JSON strictly according to the required keys and types. Return JSON only."
                ),
            },
        ]
        repair_res = chat_json(
            repair_messages,
            temperature=0.0,
            max_tokens=6144,
            use_cache=use_cache,
            providers=providers,
        )
        total_latency_ms += repair_res.latency_ms
        llm_res = repair_res
        diagnosis = LLMDiagnosis.model_validate(repair_res.data)

    # Merge deterministic red flags so rule-based catches are never silently dropped
    merged_flags = list(dict.fromkeys([*signals.detected_red_flags, *diagnosis.contract_red_flags]))

    return RescueAnalysis(
        deal_id=deal.deal_id,
        brand_name=deal.brand_name,
        creator_name=deal.creator.name,
        is_stalled=diagnosis.is_stalled,
        stall_category=diagnosis.stall_category,
        severity=diagnosis.severity,
        waiting_on=diagnosis.waiting_on,
        estimated_deal_value_usd=diagnosis.estimated_deal_value_usd or (deal.offered_budget_usd or 0.0),
        days_since_last_message=signals.days_since_last_message,
        root_cause_summary=diagnosis.root_cause_summary,
        evidence_quotes=diagnosis.evidence_quotes,
        contract_red_flags=merged_flags,
        rescue_probability=diagnosis.rescue_probability,
        recommended_action=diagnosis.recommended_action,
        next_step_owner=diagnosis.next_step_owner,
        suggested_follow_up_timing=diagnosis.suggested_follow_up_timing,
        draft_reply_subject=diagnosis.draft_reply_subject,
        draft_reply_body=diagnosis.draft_reply_body,
        alternative_angle=diagnosis.alternative_angle,
        confidence=diagnosis.confidence,
        deterministic_signals=signals,
        ai_reasoning=diagnosis.ai_reasoning,
        provider_used=llm_res.provider,
        model_used=llm_res.model,
        latency_ms=total_latency_ms,
    )


def summarize_answers(answers: list[RescueAnalysis]) -> ArenaSummary:
    counts_by_cat: dict[str, int] = {}
    counts_by_sev: dict[str, int] = {}
    total_pipeline = 0.0
    revenue_at_risk = 0.0
    stalled = 0
    healthy = 0
    walk_away = 0

    for a in answers:
        counts_by_cat[a.stall_category] = counts_by_cat.get(a.stall_category, 0) + 1
        counts_by_sev[a.severity] = counts_by_sev.get(a.severity, 0) + 1
        if a.stall_category == "walk_away_or_scam":
            walk_away += 1
        elif a.stall_category == "active_healthy":
            healthy += 1
            total_pipeline += a.estimated_deal_value_usd
        else:
            total_pipeline += a.estimated_deal_value_usd
            if a.is_stalled:
                stalled += 1
                revenue_at_risk += a.estimated_deal_value_usd

    return ArenaSummary(
        total_deals=len(answers),
        stalled_deals=stalled,
        active_healthy_deals=healthy,
        walk_away_or_scam_deals=walk_away,
        total_pipeline_usd=round(total_pipeline, 2),
        revenue_at_risk_usd=round(revenue_at_risk, 2),
        counts_by_category=dict(sorted(counts_by_cat.items())),
        counts_by_severity=dict(sorted(counts_by_sev.items())),
    )


def run_arena(
    deals: list[DealThread],
    output_path: Path = Path("arena/answers.json"),
    *,
    use_cache: bool = True,
    limit: int | None = None,
    providers: list[ProviderConfig] | None = None,
) -> ArenaOutput:
    selected = deals[:limit] if limit is not None else deals
    answers: list[RescueAnalysis] = []

    for idx, deal in enumerate(selected, start=1):
        t0 = time.perf_counter()
        result = analyze_deal(deal, use_cache=use_cache, providers=providers)
        answers.append(result)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        print(
            f"[{idx:02d}/{len(selected):02d}] {deal.deal_id} {deal.brand_name:<22} -> "
            f"{result.stall_category:<34} stalled={str(result.is_stalled):<5} "
            f"wait={result.waiting_on:<14} ({elapsed_ms}ms via {result.provider_used}/{result.model_used})"
        )

    primary_provider = answers[0].provider_used if answers else "unknown"
    primary_model = answers[0].model_used if answers else "unknown"
    arena_out = ArenaOutput(
        generated_at=datetime.now(UTC).isoformat(),
        provider=primary_provider,
        model=primary_model,
        summary=summarize_answers(answers),
        answers=answers,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(arena_out.model_dump_json(indent=2), encoding="utf-8")
    return arena_out


TONE_INSTRUCTIONS: dict[RescueTone, str] = {
    "gentle_nudge": "Warm, brief, zero-pressure bump that makes it effortless for the recipient to reply with one line (e.g., A/B choice or target date).",
    "scope_tradeoff": "Constructive negotiation play offering two clear commercial packages (e.g., preserve original fee with reduced scope/rights vs full scope with add-on pricing).",
    "polite_breakup": "Crisp, respectful closing-the-loop note creating soft urgency ('should we release the hold?') that often triggers fast replies without burning bridges.",
}


def generate_draft_variant(
    deal: DealThread,
    analysis: RescueAnalysis,
    tone: RescueTone,
    *,
    use_cache: bool = False,
    providers: list[ProviderConfig] | None = None,
) -> DraftVariantResponse:
    """Generate an alternate tactical rescue email draft in the requested tone."""
    prompt = [
        {
            "role": "system",
            "content": (
                "You are a senior creator talent manager at OVO Talent writing a short, human, ready-to-send email "
                "to rescue a stalled brand deal. Return STRICT JSON with keys: subject, body, strategy_note."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Brand: {deal.brand_name}\n"
                f"Creator: {deal.creator.name} ({deal.creator.handle})\n"
                f"Campaign: {deal.campaign_title}\n"
                f"Estimated Value: ${analysis.estimated_deal_value_usd:,.0f}\n"
                f"Stall Category: {analysis.stall_category}\n"
                f"Root Cause: {analysis.root_cause_summary}\n"
                f"Waiting On: {analysis.waiting_on}\n"
                f"Red Flags: {', '.join(analysis.contract_red_flags) or 'none'}\n"
                f"Requested Tone: {tone} — {TONE_INSTRUCTIONS[tone]}\n"
                f"Original Subject: {analysis.draft_reply_subject}\n\n"
                "Write the alternative email draft under 140 words. Return JSON only."
            ),
        },
    ]
    res = chat_json(prompt, temperature=0.35, max_tokens=1536, use_cache=use_cache, providers=providers)
    return DraftVariantResponse(
        deal_id=deal.deal_id,
        tone=tone,
        subject=str(res.data.get("subject") or analysis.draft_reply_subject),
        body=str(res.data.get("body") or analysis.draft_reply_body),
        strategy_note=str(res.data.get("strategy_note") or TONE_INSTRUCTIONS[tone]),
        provider_used=res.provider,
        model_used=res.model,
        latency_ms=res.latency_ms,
    )
