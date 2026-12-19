"""Curated synthetic OVO Talent dataset (24 deals) and flexible dataset loader.

All creator names, brand names, emails (@*.test), and deal figures are 100% synthetic.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ovo_rescue.schemas import CreatorProfile, DealThread, EmailMessage, GroundTruthEntry, SenderRole

AS_OF_REF = "2026-12-19T12:00:00Z"


def _creator(
    name: str,
    handle: str,
    platform: str,
    niche: str,
    followers: int,
    min_rate_usd: float,
    max_usage_days: int = 30,
    standard_payment_terms: str = "50% upfront / 50% Net 30",
) -> CreatorProfile:
    return CreatorProfile(
        name=name,
        handle=handle,
        platform=platform,
        niche=niche,
        followers=followers,
        min_rate_usd=min_rate_usd,
        standard_payment_terms=standard_payment_terms,
        max_usage_days=max_usage_days,
    )


def _msg(
    sender_name: str,
    sender_email: str,
    sender_role: SenderRole,
    timestamp: str,
    subject: str,
    body: str,
) -> EmailMessage:
    return EmailMessage(
        sender_name=sender_name,
        sender_email=sender_email,
        sender_role=sender_role,
        timestamp=timestamp,
        subject=subject,
        body=body,
    )


def build_synthetic_dataset() -> tuple[list[DealThread], list[GroundTruthEntry]]:
    """Build 24 realistic synthetic creator-brand deal threads across 8 classes (3 each)."""
    maya = _creator("Maya Lin", "@mayalifts", "TikTok / Instagram", "fitness & strength", 420_000, 12_000, 30)
    devon = _creator("Devon Brooks", "@devonruns", "TikTok / YouTube Shorts", "running & endurance", 280_000, 8_500, 30)
    camila = _creator("Camila Ortiz", "@camilaglows", "Instagram Reels", "beauty & skincare", 510_000, 15_000, 30)
    tessa = _creator("Tessa Nguyen", "@tessapilates", "TikTok / Instagram", "pilates & wellness", 195_000, 6_500, 30)
    marcus = _creator("Marcus Reed", "@marcusmoves", "Instagram / TikTok", "activewear & menswear", 630_000, 22_000, 45)
    priya = _creator("Priya Patel", "@priyafuels", "TikTok / Instagram", "nutrition & wellness", 310_000, 10_000, 30)
    chloe = _creator("Chloe Harper", "@chloestyleedit", "Instagram Reels", "fashion & lifestyle", 480_000, 16_000, 30)
    noah = _creator("Noah Kim", "@noahhybrid", "TikTok / Instagram", "hybrid training", 150_000, 5_000, 30)

    tm_name = "Jordan Vega (OVO Talent)"
    tm_email = "jordan@ovotalent.test"

    records: list[tuple[DealThread, GroundTruthEntry]] = [
        # --- 1. usage_rights_exclusivity_friction (3) ---
        (
            DealThread(
                deal_id="OV-001",
                brand_name="ApexCore Activewear",
                campaign_title="Q1 Sculpt Legging Launch",
                creator=maya,
                offered_budget_usd=14_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Hannah Cole",
                        "hannah@apexcore.test",
                        "brand",
                        "2026-12-03T15:10:00Z",
                        "ApexCore x Maya Lin — Q1 Sculpt Launch",
                        "Hi Jordan, we'd love Maya for 1 TikTok + 1 IG Reel for $14,000. We can share the creative brief once confirmed.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-04T10:20:00Z",
                        "Re: ApexCore x Maya Lin — Q1 Sculpt Launch",
                        "Hey Hannah! Maya loves ApexCore. $14k works for organic deliverables with 30-day organic repost rights. Send over the agreement!",
                    ),
                    _msg(
                        "Hannah Cole",
                        "hannah@apexcore.test",
                        "brand",
                        "2026-12-07T18:45:00Z",
                        "Re: ApexCore x Maya Lin — Q1 Sculpt Launch",
                        "Attached draft contract! Just to flag: our legal team included Spark Ads whitelisting and paid usage in perpetuity across Meta/TikTok, plus 12-month activewear exclusivity at the same $14k fee.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-08T14:00:00Z",
                        "Re: ApexCore x Maya Lin — Q1 Sculpt Launch",
                        "Thanks Hannah — flagging that perpetual paid usage + Spark Ads + 12-month exclusivity usually triples the rate. Happy to price 90-day Spark Ads separately or keep 30-day organic at $14k. Thoughts?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-001",
                is_stalled=True,
                stall_category="usage_rights_exclusivity_friction",
                waiting_on="brand",
                expected_red_flags=["perpetual_usage_rights", "unpaid_paid_ads_whitelisting", "broad_exclusivity"],
            ),
        ),
        (
            DealThread(
                deal_id="OV-002",
                brand_name="Solstice Glow Skincare",
                campaign_title="Winter Barrier Serum",
                creator=camila,
                offered_budget_usd=18_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Elena Ruiz",
                        "elena@solsticeglow.test",
                        "brand",
                        "2026-12-02T11:00:00Z",
                        "Solstice Glow x Camila — Winter Serum",
                        "We're ready to proceed at $18,000 for 2 IG Reels + 3 Stories. Sending contract over shortly.",
                    ),
                    _msg(
                        "Elena Ruiz",
                        "elena@solsticeglow.test",
                        "brand",
                        "2026-12-05T16:30:00Z",
                        "Re: Solstice Glow x Camila — Winter Serum",
                        "One quick addition from our paid team: we need 6 months category exclusivity covering all skincare, body care, and SPF brands, plus whitelisting rights at no added cost.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-06T09:15:00Z",
                        "Re: Solstice Glow x Camila — Winter Serum",
                        "Camila already has a standing SPF partner in Q1 so broad skincare/SPF exclusivity blocks existing revenue. Can we narrow exclusivity to barrier serums only for 60 days?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-002",
                is_stalled=True,
                stall_category="usage_rights_exclusivity_friction",
                waiting_on="brand",
                expected_red_flags=["unpaid_paid_ads_whitelisting", "broad_exclusivity"],
            ),
        ),
        (
            DealThread(
                deal_id="OV-003",
                brand_name="VoltStride Running",
                campaign_title="Carbon Plate Shoe Drop",
                creator=devon,
                offered_budget_usd=11_500,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Samir Shah",
                        "samir@voltstride.test",
                        "brand",
                        "2026-12-04T14:00:00Z",
                        "VoltStride x Devon — Shoe Drop",
                        "Hey Jordan, Devon's marathon content is a perfect fit. Budget is $11,500 for 1 TikTok + 1 YouTube Short.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-05T12:00:00Z",
                        "Re: VoltStride x Devon — Shoe Drop",
                        "Budget works! Standard agreement caps paid media usage at 30 days. Let's finalize the shoot dates.",
                    ),
                    _msg(
                        "Samir Shah",
                        "samir@voltstride.test",
                        "brand",
                        "2026-12-09T17:10:00Z",
                        "Re: VoltStride x Devon — Shoe Drop",
                        "Our media agency says they can't launch the campaign unless they get unlimited usage across OOH billboards, retail screens, and dark posting forever. Let me know if Devon can waive the licensing fee.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-003",
                is_stalled=True,
                stall_category="usage_rights_exclusivity_friction",
                waiting_on="talent_manager",
                expected_red_flags=["perpetual_usage_rights", "unpaid_paid_ads_whitelisting"],
            ),
        ),
        # --- 2. budget_scope_mismatch (3) ---
        (
            DealThread(
                deal_id="OV-004",
                brand_name="Kinetix Greens",
                campaign_title="New Year Morning Ritual",
                creator=priya,
                offered_budget_usd=5_500,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Lauren Cho",
                        "lauren@kinetixgreens.test",
                        "brand",
                        "2026-12-05T13:20:00Z",
                        "Kinetix Greens x Priya — Jan Campaign",
                        "Hi Jordan, we'd love Priya to produce 3 TikToks, 2 IG Reels, 5 Story frames, and 6 hi-res recipe photos. Our total budget ceiling is $5,500.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-06T11:10:00Z",
                        "Re: Kinetix Greens x Priya — Jan Campaign",
                        "Thanks Lauren! Priya's minimum rate for a single TikTok + Reel bundle is $10,000. For $5,500 we could potentially look at 1 Reel + Story link, or expand to the full package at $16,500. Let me know which works.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-004",
                is_stalled=True,
                stall_category="budget_scope_mismatch",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-005",
                brand_name="IronPeak Menswear",
                campaign_title="Holiday Athleisure Edit",
                creator=marcus,
                offered_budget_usd=13_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Derek Tan",
                        "derek@ironpeak.test",
                        "brand",
                        "2026-12-01T16:00:00Z",
                        "IronPeak x Marcus — Holiday Edit",
                        "We're targeting Marcus for 2 Reels + 1 TikTok + in-studio lookbook stills. Initial offer is $13,000.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-02T10:30:00Z",
                        "Re: IronPeak x Marcus — Holiday Edit",
                        "Marcus's baseline for a 2-video campaign is $22,000, and studio lookbook photography is an extra $6,000 production fee. Could IronPeak stretch closer to $20k for the video deliverables only?",
                    ),
                    _msg(
                        "Derek Tan",
                        "derek@ironpeak.test",
                        "brand",
                        "2026-12-04T19:00:00Z",
                        "Re: IronPeak x Marcus — Holiday Edit",
                        "Oof, $20k is well above our Q4 allocation — leadership capped us at $13k all-in including the stills, unless you know a creative workaround.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-005",
                is_stalled=True,
                stall_category="budget_scope_mismatch",
                waiting_on="talent_manager",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-006",
                brand_name="LumaForm Pilates",
                campaign_title="Home Reformer Mini-Series",
                creator=tessa,
                offered_budget_usd=4_200,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Nina Alvarez",
                        "nina@lumaform.test",
                        "brand",
                        "2026-12-08T10:15:00Z",
                        "LumaForm x Tessa — 4-Part Series",
                        "We want Tessa to film a 4-part TikTok tutorial series (60s each, scripted) plus raw B-roll footage for our website. Budget is $4,200 plus a gifted mat.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-08T16:40:00Z",
                        "Re: LumaForm x Tessa — 4-Part Series",
                        "Love the brand! Just to align on scope, Tessa's minimum is $6,500 for 1 scripted TikTok and raw footage carries a production buyout. Would you like to start with a single high-impact video test around $6,000?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-006",
                is_stalled=True,
                stall_category="budget_scope_mismatch",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        # --- 3. brand_approval_bottleneck (3) ---
        (
            DealThread(
                deal_id="OV-007",
                brand_name="HydraPulse Drinks",
                campaign_title="January Hydration Reset",
                creator=noah,
                offered_budget_usd=7_500,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Kevin Park",
                        "kevin@hydrapulse.test",
                        "brand",
                        "2026-12-01T14:00:00Z",
                        "HydraPulse x Noah — Jan Launch",
                        "We agree on $7,500 for 2 TikToks with 30-day organic rights. Creative concept looks awesome!",
                    ),
                    _msg(
                        "Kevin Park",
                        "kevin@hydrapulse.test",
                        "brand",
                        "2026-12-06T15:30:00Z",
                        "Re: HydraPulse x Noah — Jan Launch",
                        "Quick update: script and rate are approved on my end, just waiting on our VP of Brand and legal department to sign off on the redlines. They're slammed with year-end reviews — will ping you once they clear it.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-10T11:00:00Z",
                        "Re: HydraPulse x Noah — Jan Launch",
                        "Checking in on legal/VP sign-off so Noah can hold his Jan 5 filming slot!",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-007",
                is_stalled=True,
                stall_category="brand_approval_bottleneck",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-008",
                brand_name="VelvetThread Fashion",
                campaign_title="Resort Capsule Preview",
                creator=chloe,
                offered_budget_usd=21_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Rachel Meyer",
                        "rachel@velvetthread.test",
                        "brand",
                        "2026-11-28T13:00:00Z",
                        "VelvetThread x Chloe — Resort Capsule",
                        "Agreed on $21,000, 2 IG Reels + 4 Stories, 50/50 payment terms. Submitting the insertion order to finance today.",
                    ),
                    _msg(
                        "Rachel Meyer",
                        "rachel@velvetthread.test",
                        "brand",
                        "2026-12-04T17:15:00Z",
                        "Re: VelvetThread x Chloe — Resort Capsule",
                        "Sorry for the lag! Our finance controller and PR director are both reviewing vendor setup in our new procurement portal. Nothing on Chloe's side changed, we're just stuck waiting for the internal PO number.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-09T10:00:00Z",
                        "Re: VelvetThread x Chloe — Resort Capsule",
                        "Totally understand year-end procurement queues. Any ETA on the PO so we can release the sample shipment and lock shoot dates?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-008",
                is_stalled=True,
                stall_category="brand_approval_bottleneck",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-009",
                brand_name="AeroFlex Gear",
                campaign_title="Winter Trail Series",
                creator=devon,
                offered_budget_usd=10_500,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Toby Grant",
                        "toby@aeroflex.test",
                        "brand",
                        "2026-12-02T09:40:00Z",
                        "AeroFlex x Devon — Trail Series",
                        "Terms are finalized at $10,500! Devon submitted his rough cut link yesterday — thank you for hitting the deadline.",
                    ),
                    _msg(
                        "Toby Grant",
                        "toby@aeroflex.test",
                        "brand",
                        "2026-12-07T18:20:00Z",
                        "Re: AeroFlex x Devon — Trail Series",
                        "Rough cut looks great to me, waiting on our compliance officer and product marketing team to return consolidated notes before Devon posts.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-009",
                is_stalled=True,
                stall_category="brand_approval_bottleneck",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        # --- 4. brand_ghosting_post_pitch (3) ---
        (
            DealThread(
                deal_id="OV-010",
                brand_name="PureStride Nutrition",
                campaign_title="Protein Bar Retail Push",
                creator=maya,
                offered_budget_usd=15_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Allison Greer",
                        "allison@purestride.test",
                        "brand",
                        "2026-11-29T16:10:00Z",
                        "PureStride x Maya — Retail Push",
                        "Hi Jordan! We're launching at Target next month and Maya is top of our shortlist (~$15k budget). Could you share her media kit, audience demo split, and 2 creative hooks?",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-11-30T11:25:00Z",
                        "Re: PureStride x Maya — Retail Push",
                        "Here's Maya's updated media kit (68% US female 18-34, 6.2% avg ER) plus two Target aisle taste-test hook concepts! Let us know what you think.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-05T14:00:00Z",
                        "Re: PureStride x Maya — Retail Push",
                        "Bumping this up to the top of your inbox in case it got buried — still happy to hold Maya's Target launch week!",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-010",
                is_stalled=True,
                stall_category="brand_ghosting_post_pitch",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-011",
                brand_name="GlowLab Cosmetics",
                campaign_title="Lip Oil Drop",
                creator=camila,
                offered_budget_usd=19_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Monica Diaz",
                        "monica@glowlab.test",
                        "brand",
                        "2026-12-02T12:00:00Z",
                        "GlowLab x Camila — Lip Oil",
                        "Obsessed with Camila's transitions! Estimated budget is $19k for launch week. Can you send her rate card and Q1 availability?",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-02T15:05:00Z",
                        "Re: GlowLab x Camila — Lip Oil",
                        "Sent over Camila's full rate card, media kit, and open dates (Jan 8–22). Would love to jump on a quick 10-min brief call whenever you're free!",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-011",
                is_stalled=True,
                stall_category="brand_ghosting_post_pitch",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-012",
                brand_name="ZenCore Recovery",
                campaign_title="Cold Plunge & Mobility App",
                creator=marcus,
                offered_budget_usd=25_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Greg Foster",
                        "greg@zencore.test",
                        "brand",
                        "2026-11-26T10:00:00Z",
                        "ZenCore x Marcus — App Launch",
                        "We're looking at a $25k ambassador package for Q1. Send over Marcus's pitch deck and past conversion case studies please!",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-11-27T17:30:00Z",
                        "Re: ZenCore x Marcus — App Launch",
                        "Attached custom 4-slide pitch deck + two past wellness app ROAS case studies (4.1x and 3.6x). Looking forward to feedback!",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-04T09:00:00Z",
                        "Re: ZenCore x Marcus — App Launch",
                        "Following up on the pitch deck — any update from your end?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-012",
                is_stalled=True,
                stall_category="brand_ghosting_post_pitch",
                waiting_on="brand",
                expected_red_flags=[],
            ),
        ),
        # --- 5. creator_bottleneck (3) ---
        (
            DealThread(
                deal_id="OV-013",
                brand_name="Forme Studio Apparel",
                campaign_title="New Year Pilates Capsule",
                creator=tessa,
                offered_budget_usd=8_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Chloe Kim",
                        "chloe@formestudio.test",
                        "brand",
                        "2026-12-04T15:00:00Z",
                        "Forme Studio x Tessa — Capsule",
                        "Contract is signed and product arrived on Dec 3! Just need Tessa's first draft video by Dec 10 so we hit our Dec 15 launch.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-05T09:00:00Z",
                        "Re: Forme Studio x Tessa — Capsule",
                        "Looping Tessa in — @Tessa can you confirm upload timing for the rough cut?",
                    ),
                    _msg(
                        "Chloe Kim",
                        "chloe@formestudio.test",
                        "brand",
                        "2026-12-11T17:45:00Z",
                        "Re: Forme Studio x Tessa — Capsule",
                        "Hey Jordan, we missed the Dec 10 draft window and haven't heard back from Tessa yet. Do we still have her locked for filming this week or should we push the launch?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-013",
                is_stalled=True,
                stall_category="creator_bottleneck",
                waiting_on="creator",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-014",
                brand_name="PulseFit Wearables",
                campaign_title="Sleep Score Challenge",
                creator=devon,
                offered_budget_usd=12_500,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Claire Bennett",
                        "claire@pulsefit.test",
                        "brand",
                        "2026-12-06T14:00:00Z",
                        "PulseFit x Devon — Contract Ready",
                        "Everything is approved at $12,500! We just need Devon's W-9, preferred shipping address, and confirmation that he doesn't have an active conflict with another wearable brand.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-07T10:00:00Z",
                        "Re: PulseFit x Devon — Contract Ready",
                        "Thanks Claire! I texted Devon to send over his W-9 and confirm wearable exclusivity — waiting on him to reply after his race trip.",
                    ),
                    _msg(
                        "Claire Bennett",
                        "claire@pulsefit.test",
                        "brand",
                        "2026-12-12T16:15:00Z",
                        "Re: PulseFit x Devon — Contract Ready",
                        "Gentle bump — our warehouse closes holiday shipments on Dec 20 so we need Devon's confirmation soon to get him the band in time.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-014",
                is_stalled=True,
                stall_category="creator_bottleneck",
                waiting_on="creator",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-015",
                brand_name="SavorMatcha Co.",
                campaign_title="Morning Matcha Routine",
                creator=priya,
                offered_budget_usd=11_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Grace Liu",
                        "grace@savormatcha.test",
                        "brand",
                        "2026-12-08T11:30:00Z",
                        "SavorMatcha x Priya — Concept Check",
                        "Awesome, we love the terms ($11,000, 1 TikTok + 1 Reel). Can Priya confirm which of the 3 flavors she wants to feature and approve the talking points doc?",
                    ),
                    _msg(
                        "Priya Patel",
                        "priya@creator.test",
                        "creator",
                        "2026-12-09T20:10:00Z",
                        "Re: SavorMatcha x Priya — Concept Check",
                        "Hey! Swamped filming two shoots this week, I'll look at the talking points tonight and let you know!",
                    ),
                    _msg(
                        "Grace Liu",
                        "grace@savormatcha.test",
                        "brand",
                        "2026-12-13T15:00:00Z",
                        "Re: SavorMatcha x Priya — Concept Check",
                        "Checking back in — still waiting on Priya's flavor pick and talking points ok so we can issue the brief link.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-015",
                is_stalled=True,
                stall_category="creator_bottleneck",
                waiting_on="creator",
                expected_red_flags=[],
            ),
        ),
        # --- 6. payment_contract_terms_blocker (3) ---
        (
            DealThread(
                deal_id="OV-016",
                brand_name="NordicChic Apparel",
                campaign_title="Winter Coat Lookbook",
                creator=chloe,
                offered_budget_usd=24_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Anders Holm",
                        "anders@nordicchic.test",
                        "brand",
                        "2026-12-03T13:00:00Z",
                        "NordicChic x Chloe — Contract",
                        "Rate ($24,000) and creative scope are aligned! Attached is our standard vendor agreement for signature.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-04T15:20:00Z",
                        "Re: NordicChic x Chloe — Contract",
                        "Reviewed the agreement — two blockers for us: section 4 lists Net 90 payment upon campaign completion (with no upfront deposit), and section 7 allows unlimited revisions. Chloe's standard is 50% upfront / 50% Net 30 and max 2 revision rounds.",
                    ),
                    _msg(
                        "Anders Holm",
                        "anders@nordicchic.test",
                        "brand",
                        "2026-12-06T11:45:00Z",
                        "Re: NordicChic x Chloe — Contract",
                        "Accounting rarely waives Net 90 on new vendors — I asked if we can do Net 60, haven't gotten traction yet. Let me know if Chloe can sign as-is to start shipping.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-016",
                is_stalled=True,
                stall_category="payment_contract_terms_blocker",
                waiting_on="talent_manager",
                expected_red_flags=["slow_payment_terms", "unlimited_revisions"],
            ),
        ),
        (
            DealThread(
                deal_id="OV-017",
                brand_name="Elevate Supplements",
                campaign_title="Electrolyte Launch",
                creator=marcus,
                offered_budget_usd=30_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Dana Brooks",
                        "dana@elevatesupps.test",
                        "brand",
                        "2026-12-02T14:30:00Z",
                        "Elevate x Marcus — SOW",
                        "Super excited to lock $30,000! Our SOW is set to Net 60 after the final post goes live, and we include a 50% kill fee waiver if creative direction shifts.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-04T10:10:00Z",
                        "Re: Elevate x Marcus — SOW",
                        "For a $30k commitment, we need a 50% deposit upon signature and Net 30 balance, plus standard kill-fee protection if the campaign cancels after production starts. Can AP adjust the invoice schedule?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-017",
                is_stalled=True,
                stall_category="payment_contract_terms_blocker",
                waiting_on="brand",
                expected_red_flags=["slow_payment_terms"],
            ),
        ),
        (
            DealThread(
                deal_id="OV-018",
                brand_name="AuraBalance Wellness",
                campaign_title="Magnesium Sleep Gummies",
                creator=priya,
                offered_budget_usd=13_500,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Owen Price",
                        "owen@aurabalance.test",
                        "brand",
                        "2026-12-05T16:00:00Z",
                        "AuraBalance x Priya — Draft Agreement",
                        "We're aligned on $13,500 and the 2-video timeline. Please note our contract states payment is Net 60 upon campaign completion and includes unlimited revisions until brand sign-off.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-07T12:00:00Z",
                        "Re: AuraBalance x Priya — Draft Agreement",
                        "Flagging two standard redlines before signing: capping revisions at 2 rounds (extra rounds billed separately) and shortening payment from Net 60 to 50% upfront / Net 30. Let us know if that works!",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-018",
                is_stalled=True,
                stall_category="payment_contract_terms_blocker",
                waiting_on="brand",
                expected_red_flags=["slow_payment_terms", "unlimited_revisions"],
            ),
        ),
        # --- 7. active_healthy (3 control cases) ---
        (
            DealThread(
                deal_id="OV-019",
                brand_name="PeakMotion Athletics",
                campaign_title="Spring Running Preview",
                creator=devon,
                offered_budget_usd=11_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Mia Santos",
                        "mia@peakmotion.test",
                        "brand",
                        "2026-12-17T15:00:00Z",
                        "PeakMotion x Devon — Contract Signed!",
                        "Both sides signed the $11,000 agreement (50/50 Net 30, 30-day organic rights). Deposit invoice is scheduled for tomorrow morning.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-18T18:30:00Z",
                        "Re: PeakMotion x Devon — Contract Signed!",
                        "Amazing! Tracking confirmed the gear arrives Monday. Devon is locked to shoot Tuesday and upload draft 1 by Dec 24.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-019",
                is_stalled=False,
                stall_category="active_healthy",
                waiting_on="none",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-020",
                brand_name="DewDrop Beauty",
                campaign_title="Holiday Lip Balm Edit",
                creator=camila,
                offered_budget_usd=16_500,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Sophie Lin",
                        "sophie@dewdrop.test",
                        "brand",
                        "2026-12-18T11:00:00Z",
                        "DewDrop x Camila — Draft Feedback",
                        "Just watched the Reel cut — obsessed! Only one tiny tweak: swap the closing caption to include the promo code DEWDROP15. Everything else is approved.",
                    ),
                    _msg(
                        tm_name,
                        tm_email,
                        "talent_manager",
                        "2026-12-19T06:00:00Z",
                        "Re: DewDrop x Camila — Draft Feedback",
                        "Easy! Camila will update the caption and send the final link before noon today for scheduled posting tomorrow.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-020",
                is_stalled=False,
                stall_category="active_healthy",
                waiting_on="none",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-021",
                brand_name="CoreFuel Bars",
                campaign_title="Gym Bag Essential",
                creator=noah,
                offered_budget_usd=6_200,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Ryan Ortiz",
                        "ryan@corefuel.test",
                        "brand",
                        "2026-12-18T20:00:00Z",
                        "CoreFuel x Noah — Quick Intro",
                        "Hi Jordan, we'd love to book Noah for 1 TikTok in January at $6,200 with 30-day organic rights and 50/50 payment. Free for a quick kick-off call Monday?",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-021",
                is_stalled=False,
                stall_category="active_healthy",
                waiting_on="talent_manager",
                expected_red_flags=[],
            ),
        ),
        # --- 8. walk_away_or_scam (3 control cases: 2 scams + 1 clean cancellation) ---
        (
            DealThread(
                deal_id="OV-022",
                brand_name="Gymshark",
                campaign_title="VIP Global Ambassador 2027",
                creator=maya,
                offered_budget_usd=35_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Brand Manager Jessica",
                        "gymshark.collabs.team@gmail.com",
                        "brand",
                        "2026-12-10T08:15:00Z",
                        "URGENT: $35,000 Paid Ambassador Invitation",
                        "Congrats! You are selected for a $35,000 Gymshark partnership. To claim your kit and lock your contract, please pay only shipping ($89.99 ambassador fee) and message our coordinator on Telegram @gs_vip_deals within 2 hours or forfeit your spot!",
                    ),
                    _msg(
                        "Brand Manager Jessica",
                        "gymshark.collabs.team@gmail.com",
                        "brand",
                        "2026-12-12T08:20:00Z",
                        "Re: URGENT: $35,000 Paid Ambassador Invitation",
                        "Click here to verify payment and claim your payout link immediately to avoid suspension from our creator roster.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-022",
                is_stalled=False,
                stall_category="walk_away_or_scam",
                waiting_on="none",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-023",
                brand_name="Celsius Energy",
                campaign_title="Summer Tour Sponsorship",
                creator=marcus,
                offered_budget_usd=28_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Alex Partnerships",
                        "payouts@c3lsius-collabs.vip",
                        "brand",
                        "2026-12-09T04:10:00Z",
                        "Celsius Paid Sponsorship — Wire Setup Required",
                        "We are offering $28,000 via wire transfer / crypto USDT. Please move to WhatsApp only and send a refundable deposit of $250 to activate your brand portal account and verify your payment.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-023",
                is_stalled=False,
                stall_category="walk_away_or_scam",
                waiting_on="none",
                expected_red_flags=[],
            ),
        ),
        (
            DealThread(
                deal_id="OV-024",
                brand_name="Breeze Yoga Co.",
                campaign_title="Q1 Studio Opening",
                creator=tessa,
                offered_budget_usd=9_000,
                as_of=AS_OF_REF,
                messages=[
                    _msg(
                        "Meredith Wells",
                        "meredith@breezeyoga.test",
                        "brand",
                        "2026-12-03T12:00:00Z",
                        "Breeze Yoga x Tessa — Q1 Update",
                        "Hi Jordan, thank you for sending Tessa's concepts! We loved her work and originally planned a $9,000 launch.",
                    ),
                    _msg(
                        "Meredith Wells",
                        "meredith@breezeyoga.test",
                        "brand",
                        "2026-12-08T17:00:00Z",
                        "Re: Breeze Yoga x Tessa — Q1 Update",
                        "Unfortunately our parent company froze the entire Q1 influencer marketing budget and canceled the regional launch. We won't be moving forward with any paid partnerships until Q3 at the earliest — please release Tessa's calendar hold.",
                    ),
                ],
            ),
            GroundTruthEntry(
                deal_id="OV-024",
                is_stalled=False,
                stall_category="walk_away_or_scam",
                waiting_on="none",
                expected_red_flags=[],
            ),
        ),
    ]

    deals = [d for d, _ in records]
    truth = [t for _, t in records]
    return deals, truth


def write_synthetic_dataset(
    deals_path: Path = Path("data/deals.json"),
    truth_path: Path = Path("data/ground_truth.json"),
) -> tuple[list[DealThread], list[GroundTruthEntry]]:
    deals, truth = build_synthetic_dataset()
    deals_path.parent.mkdir(parents=True, exist_ok=True)
    truth_path.parent.mkdir(parents=True, exist_ok=True)
    deals_path.write_text(
        json.dumps([d.model_dump() for d in deals], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    truth_path.write_text(
        json.dumps([t.model_dump() for t in truth], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return deals, truth


def _normalize_generic_deal(raw: dict[str, Any], index: int) -> DealThread:
    """Adapt unseen organizer JSON/JSONL email threads into DealThread."""
    deal_id = str(raw.get("deal_id") or raw.get("thread_id") or raw.get("id") or f"EXT-{index + 1:03d}")
    brand_name = str(raw.get("brand_name") or raw.get("brand") or raw.get("company") or "Unknown Brand")
    campaign_title = str(raw.get("campaign_title") or raw.get("campaign") or raw.get("subject") or "Brand Partnership")
    as_of = str(raw.get("as_of") or AS_OF_REF)

    offered_budget: float | None = None
    for key in ("offered_budget_usd", "budget_usd", "budget", "offer_amount"):
        if raw.get(key) is not None:
            try:
                offered_budget = float(str(raw[key]).replace("$", "").replace(",", ""))
                break
            except ValueError:
                pass

    raw_creator = raw.get("creator")
    if isinstance(raw_creator, dict):
        creator = CreatorProfile(
            name=str(raw_creator.get("name") or "Creator"),
            handle=str(raw_creator.get("handle") or "@creator"),
            platform=str(raw_creator.get("platform") or "Instagram/TikTok"),
            niche=str(raw_creator.get("niche") or "lifestyle"),
            followers=int(raw_creator.get("followers") or 0),
            min_rate_usd=float(raw_creator.get("min_rate_usd") or raw_creator.get("rate") or 0.0),
            standard_payment_terms=str(raw_creator.get("standard_payment_terms") or "50% upfront / 50% Net 30"),
            max_usage_days=int(raw_creator.get("max_usage_days") or 30),
        )
    else:
        creator = CreatorProfile(name=str(raw_creator or "Creator"))

    raw_messages = raw.get("messages") or raw.get("emails") or raw.get("thread")
    messages: list[EmailMessage] = []
    if isinstance(raw_messages, list) and raw_messages:
        for i, m in enumerate(raw_messages):
            if not isinstance(m, dict):
                continue
            role_raw = str(m.get("sender_role") or m.get("role") or "unknown").lower()
            role: SenderRole = (
                role_raw if role_raw in ("brand", "talent_manager", "creator") else "unknown"
            )
            messages.append(
                EmailMessage(
                    sender_name=str(m.get("sender_name") or m.get("from_name") or m.get("sender") or "Sender"),
                    sender_email=str(m.get("sender_email") or m.get("from") or m.get("email") or "unknown@example.test"),
                    sender_role=role,
                    timestamp=str(m.get("timestamp") or m.get("date") or m.get("sent_at") or as_of),
                    subject=str(m.get("subject") or campaign_title),
                    body=str(m.get("body") or m.get("text") or m.get("content") or ""),
                )
            )
    else:
        body = str(raw.get("body") or raw.get("text") or raw.get("content") or "")
        messages.append(
            EmailMessage(
                sender_name=str(raw.get("sender_name") or raw.get("from_name") or brand_name),
                sender_email=str(raw.get("sender_email") or raw.get("from") or "unknown@example.test"),
                sender_role="brand",
                timestamp=str(raw.get("timestamp") or raw.get("date") or as_of),
                subject=str(raw.get("subject") or campaign_title),
                body=body,
            )
        )

    if not messages:
        raise ValueError(f"Deal {deal_id} has no messages")

    return DealThread(
        deal_id=deal_id,
        brand_name=brand_name,
        campaign_title=campaign_title,
        creator=creator,
        offered_budget_usd=offered_budget,
        as_of=as_of,
        messages=messages,
    )


def load_deals(path: Path) -> list[DealThread]:
    """Load deals from JSON list, JSON wrapper object, or JSONL file."""
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []

    raw_items: list[dict[str, Any]]
    if path.suffix.lower() == ".jsonl":
        raw_items = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            raw_items = parsed
        elif isinstance(parsed, dict):
            for key in ("deals", "threads", "emails", "items", "data"):
                if isinstance(parsed.get(key), list):
                    raw_items = parsed[key]
                    break
            else:
                raw_items = [parsed]
        else:
            raise ValueError(f"Unsupported JSON root type in {path}: {type(parsed).__name__}")

    deals: list[DealThread] = []
    for idx, item in enumerate(raw_items):
        try:
            deals.append(DealThread.model_validate(item))
        except Exception:
            deals.append(_normalize_generic_deal(item, idx))
    return deals


def load_ground_truth(path: Path) -> list[GroundTruthEntry]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [GroundTruthEntry.model_validate(item) for item in data]


def parse_raw_thread_text(
    raw_text: str,
    *,
    deal_id: str = "LIVE-001",
    brand_name: str = "Unknown Brand",
    creator_name: str = "Maya Lin",
    min_rate_usd: float = 10_000.0,
    offered_budget_usd: float | None = None,
    as_of: str = AS_OF_REF,
) -> DealThread:
    """Parse pasted raw email text into a DealThread for the live analyze modal."""
    blocks = [b.strip() for b in re.split(r"\n-{3,}\n|\n\n(?=From:)", raw_text.strip()) if b.strip()]
    messages: list[EmailMessage] = []
    for idx, block in enumerate(blocks or [raw_text.strip()]):
        sender_name = brand_name if idx % 2 == 0 else "Jordan Vega (OVO Talent)"
        sender_email = "contact@brand.test" if idx % 2 == 0 else "jordan@ovotalent.test"
        sender_role: SenderRole = "brand" if idx % 2 == 0 else "talent_manager"
        subject = "Brand Partnership Thread"
        timestamp = as_of
        body_lines: list[str] = []

        for line in block.splitlines():
            low = line.lower()
            if low.startswith("from:"):
                val = line.split(":", 1)[1].strip()
                email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", val)
                if email_match:
                    sender_email = email_match.group(0)
                    sender_name = val.replace(f"<{sender_email}>", "").replace(sender_email, "").strip() or sender_email
                else:
                    sender_name = val
                if "ovotalent" in sender_email.lower() or "talent manager" in low:
                    sender_role = "talent_manager"
                elif "creator" in sender_email.lower() or creator_name.lower() in sender_name.lower():
                    sender_role = "creator"
                else:
                    sender_role = "brand"
            elif low.startswith("subject:"):
                subject = line.split(":", 1)[1].strip()
            elif low.startswith("date:") or low.startswith("timestamp:"):
                raw_ts = line.split(":", 1)[1].strip()
                if re.match(r"\d{4}-\d{2}-\d{2}", raw_ts):
                    timestamp = raw_ts if "T" in raw_ts else f"{raw_ts}T12:00:00Z"
            else:
                body_lines.append(line)

        messages.append(
            EmailMessage(
                sender_name=sender_name,
                sender_email=sender_email,
                sender_role=sender_role,
                timestamp=timestamp,
                subject=subject,
                body="\n".join(body_lines).strip() or block,
            )
        )

    return DealThread(
        deal_id=deal_id,
        brand_name=brand_name,
        campaign_title=messages[0].subject if messages else "Brand Partnership",
        creator=CreatorProfile(name=creator_name, min_rate_usd=min_rate_usd),
        offered_budget_usd=offered_budget_usd,
        as_of=as_of,
        messages=messages,
    )
