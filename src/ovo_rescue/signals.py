"""Deterministic Python signal extraction for creator-brand deal threads.

Zero LLM calls: computes exact timing, rate-card math, contract red flags,
scam indicators, and an explainable urgency score.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from ovo_rescue.schemas import DealThread, DeterministicSignals

FREE_EMAIL_DOMAINS = frozenset(
    {
        "gmail.com",
        "outlook.com",
        "hotmail.com",
        "yahoo.com",
        "icloud.com",
        "protonmail.com",
        "aol.com",
    }
)

CONTRACT_RED_FLAG_PATTERNS: list[tuple[str, tuple[re.Pattern[str], ...]]] = [
    (
        "perpetual_usage_rights",
        (
            re.compile(r"\bin\s+perpetuity\b", re.I),
            re.compile(r"\bperpetual\s+(?:usage|license|rights|paid|term)?", re.I),
            re.compile(r"\buse\s+(?:it|them|this|the\s+content)\s+forever\b", re.I),
            re.compile(r"\bunlimited\s+usage\b", re.I),
        ),
    ),
    (
        "unpaid_paid_ads_whitelisting",
        (
            re.compile(r"\bspark\s+ads?\b", re.I),
            re.compile(r"\bwhitelist(?:ing|ed)?\b", re.I),
            re.compile(r"\bpaid\s+(?:usage|amplification|media|social\s+ads?|ad\s+rights?)\b", re.I),
            re.compile(r"\bdark\s+post(?:ing|s)?\b", re.I),
            re.compile(r"\bpartnership\s+ads?\b", re.I),
        ),
    ),
    (
        "broad_exclusivity",
        (
            re.compile(r"\bexclusivit(?:y|ies)\b", re.I),
            re.compile(r"\bnon[-\s]?compete\b", re.I),
            re.compile(r"\b(?:6|six|9|nine|12|twelve)[-\s]?months?\b.*\b(?:exclusiv|compet|category|other\s+brand)", re.I),
            re.compile(r"\b(?:exclusiv|compet|category)\b.*\b(?:6|six|9|nine|12|twelve)[-\s]?months?\b", re.I),
        ),
    ),
    (
        "slow_payment_terms",
        (
            re.compile(r"\bnet[-\s]?60\b", re.I),
            re.compile(r"\bnet[-\s]?90\b", re.I),
            re.compile(r"\bnet[-\s]?120\b", re.I),
            re.compile(r"\bupon\s+campaign\s+completion\b", re.I),
            re.compile(r"\b60\s+days?\s+(?:after|post|from)\b", re.I),
            re.compile(r"\b90\s+days?\s+(?:after|post|from)\b", re.I),
        ),
    ),
    (
        "unlimited_revisions",
        (
            re.compile(r"\bunlimited\s+revisions?\b", re.I),
            re.compile(r"\bas\s+many\s+revisions?\s+as\s+(?:needed|required)\b", re.I),
        ),
    ),
]

SCAM_TEXT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("upfront_shipping_or_fee", re.compile(r"\b(?:pay\s+(?:only\s+)?shipping|shipping\s+and\s+handling\s+fee|ambassador\s+fee|onboarding\s+fee|refundable\s+deposit)\b", re.I)),
    ("wire_or_crypto_pressure", re.compile(r"\b(?:wire\s+transfer|crypto|usdt|bitcoin|gift\s+card|zelle\s+first|venmo\s+first)\b", re.I)),
    ("off_platform_messaging", re.compile(r"\b(?:telegram|whatsapp\s+only|move\s+to\s+whatsapp|contact\s+on\s+telegram)\b", re.I)),
    ("suspicious_verification_link", re.compile(r"\b(?:click\s+here\s+to\s+verify|verify\s+(?:your\s+)?payment|claim\s+your\s+payout|login\s+to\s+release\s+funds)\b", re.I)),
    ("fake_urgency_threat", re.compile(r"\b(?:within\s+2\s+hours\s+or\s+forfeit|immediately\s+to\s+avoid\s+suspension)\b", re.I)),
]

# Simple typosquat / impersonation hints (e.g., gyrmshark, n1ke, cel5ius, -collabs.vip)
SUSPICIOUS_DOMAIN_RE = re.compile(
    r"(?:collabs?|partnerships?|pr|team|talent)[-.]?(?:vip|xyz|click|top|info|club|online)$"
    r"|(?:0|1|3|5)(?=[a-z])"
    r"|-official-|-verify|-payout|-portal",
    re.I,
)


def _parse_iso(ts: str) -> datetime:
    normalized = ts.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _detect_red_flags(combined_text: str) -> list[str]:
    flags: list[str] = []
    for name, patterns in CONTRACT_RED_FLAG_PATTERNS:
        if any(p.search(combined_text) for p in patterns):
            flags.append(name)
    return flags


def _detect_scam_indicators(deal: DealThread, combined_text: str) -> list[str]:
    indicators: list[str] = []

    for name, pattern in SCAM_TEXT_PATTERNS:
        if pattern.search(combined_text):
            indicators.append(name)

    brand_tokens = [tok for tok in re.findall(r"[a-z0-9]+", deal.brand_name.lower()) if len(tok) >= 3]
    for msg in deal.messages:
        if msg.sender_role != "brand":
            continue
        if "@" not in msg.sender_email:
            continue
        local, domain = msg.sender_email.lower().rsplit("@", 1)
        domain = domain.strip()
        if domain in FREE_EMAIL_DOMAINS:
            # Flag free domains representing a brand deal
            indicators.append(f"free_email_domain:{domain}")
        elif SUSPICIOUS_DOMAIN_RE.search(domain):
            indicators.append(f"suspicious_domain:{domain}")
        elif brand_tokens and not any(tok in domain for tok in brand_tokens) and not domain.endswith(".test"):
            # Don't flag obvious agency/management domains or .test synthetic domains unless they look odd
            if any(hint in local for hint in ("collabs", "ambassador", "seeding", "payout")):
                indicators.append(f"brand_domain_mismatch:{domain}")

    # Deduplicate preserving order
    return list(dict.fromkeys(indicators))


def extract_signals(deal: DealThread) -> DeterministicSignals:
    """Extract deterministic, reproducible signals from a deal thread."""
    sorted_msgs = sorted(deal.messages, key=lambda m: _parse_iso(m.timestamp))
    last_msg = sorted_msgs[-1]
    as_of_dt = _parse_iso(deal.as_of)
    last_dt = _parse_iso(last_msg.timestamp)
    days_silent = max(0.0, round((as_of_dt - last_dt).total_seconds() / 86400.0, 1))

    combined_text = "\n\n".join(f"{m.subject}\n{m.body}" for m in sorted_msgs)
    red_flags = _detect_red_flags(combined_text)
    scam_indicators = _detect_scam_indicators(deal, combined_text)

    rate_card_gap_pct: float | None = None
    if deal.offered_budget_usd is not None and deal.creator.min_rate_usd > 0:
        gap = (deal.creator.min_rate_usd - deal.offered_budget_usd) / deal.creator.min_rate_usd * 100.0
        rate_card_gap_pct = round(gap, 1)

    urgency = _compute_urgency_score(
        days_silent=days_silent,
        offered_budget=deal.offered_budget_usd or deal.creator.min_rate_usd,
        red_flags=red_flags,
        scam_indicators=scam_indicators,
        rate_card_gap_pct=rate_card_gap_pct,
    )

    return DeterministicSignals(
        days_since_last_message=days_silent,
        message_count=len(sorted_msgs),
        last_sender_role=last_msg.sender_role,
        rate_card_gap_pct=rate_card_gap_pct,
        detected_red_flags=red_flags,
        scam_indicators=scam_indicators,
        urgency_score=urgency,
    )


def _compute_urgency_score(
    *,
    days_silent: float,
    offered_budget: float,
    red_flags: list[str],
    scam_indicators: list[str],
    rate_card_gap_pct: float | None,
) -> int:
    # Strong scam signals or very fresh active threads without blockers -> urgency 0
    if len(scam_indicators) >= 2:
        return 0
    if days_silent < 2.0 and not red_flags and (rate_card_gap_pct is None or rate_card_gap_pct <= 15.0):
        return 0

    score = 0

    # Time staleness component (0-40)
    if days_silent >= 14:
        score += 40
    elif days_silent >= 7:
        score += 32
    elif days_silent >= 4:
        score += 22
    elif days_silent >= 2:
        score += 12

    # Deal value component (0-30)
    if offered_budget >= 20000:
        score += 30
    elif offered_budget >= 10000:
        score += 22
    elif offered_budget >= 5000:
        score += 14
    elif offered_budget > 0:
        score += 8

    # Friction / blocker component (0-30)
    score += min(20, len(red_flags) * 8)
    if rate_card_gap_pct is not None and rate_card_gap_pct >= 25:
        score += 10
    elif rate_card_gap_pct is not None and rate_card_gap_pct >= 10:
        score += 5

    # Single mild scam flag dampens priority slightly without killing review
    if len(scam_indicators) == 1:
        score = max(0, score - 10)

    return max(0, min(100, int(score)))
