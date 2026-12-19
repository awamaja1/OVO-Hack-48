"""Reproducible evaluator comparing arena/answers.json against data/ground_truth.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ovo_rescue.schemas import ALL_STALL_CATEGORIES, ArenaOutput, GroundTruthEntry


def _binary_f1(y_true: list[bool], y_pred: list[bool]) -> float:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if not t and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and not p)
    denom = 2 * tp + fp + fn
    return round((2 * tp) / denom, 4) if denom > 0 else 0.0


def evaluate_answers(
    arena_output: ArenaOutput,
    ground_truth: list[GroundTruthEntry],
) -> dict[str, Any]:
    truth_map = {g.deal_id: g for g in ground_truth}
    ans_map = {a.deal_id: a for a in arena_output.answers}

    paired = [(truth_map[did], ans_map[did]) for did in truth_map if did in ans_map]
    total = len(paired)
    if total == 0:
        raise ValueError("No overlapping deal_ids between answers.json and ground_truth.json")

    schema_valid = len(arena_output.answers)
    stalled_true = [t.is_stalled for t, _ in paired]
    stalled_pred = [a.is_stalled for _, a in paired]

    stalled_acc = sum(1 for t, p in zip(stalled_true, stalled_pred) if t == p) / total
    stalled_f1 = _binary_f1(stalled_true, stalled_pred)
    cat_acc = sum(1 for t, a in paired if t.stall_category == a.stall_category) / total
    wait_acc = sum(1 for t, a in paired if t.waiting_on == a.waiting_on) / total

    per_category: dict[str, dict[str, float | int]] = {}
    f1_scores: list[float] = []
    for cat in ALL_STALL_CATEGORIES:
        tp = sum(1 for t, a in paired if t.stall_category == cat and a.stall_category == cat)
        fp = sum(1 for t, a in paired if t.stall_category != cat and a.stall_category == cat)
        fn = sum(1 for t, a in paired if t.stall_category == cat and a.stall_category != cat)
        support = tp + fn
        if support == 0 and fp == 0:
            continue
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        if support > 0:
            f1_scores.append(f1)
        per_category[cat] = {
            "support": support,
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
        }

    macro_f1 = sum(f1_scores) / len(f1_scores) if f1_scores else 0.0
    avg_latency_ms = round(sum(a.latency_ms for _, a in paired) / total, 1)

    mismatches = []
    for t, a in paired:
        if t.is_stalled != a.is_stalled or t.stall_category != a.stall_category or t.waiting_on != a.waiting_on:
            mismatches.append(
                {
                    "deal_id": t.deal_id,
                    "brand_name": a.brand_name,
                    "expected": {
                        "is_stalled": t.is_stalled,
                        "stall_category": t.stall_category,
                        "waiting_on": t.waiting_on,
                    },
                    "predicted": {
                        "is_stalled": a.is_stalled,
                        "stall_category": a.stall_category,
                        "waiting_on": a.waiting_on,
                    },
                }
            )

    return {
        "schema_version": arena_output.schema_version,
        "provider": arena_output.provider,
        "model": arena_output.model,
        "total_cases": total,
        "schema_valid_rate": round(schema_valid / max(1, len(arena_output.answers)), 4),
        "stalled_binary_accuracy": round(stalled_acc, 4),
        "stalled_binary_f1": round(stalled_f1, 4),
        "category_accuracy": round(cat_acc, 4),
        "category_macro_f1": round(macro_f1, 4),
        "waiting_on_accuracy": round(wait_acc, 4),
        "avg_latency_ms": avg_latency_ms,
        "per_category_metrics": per_category,
        "mismatches": mismatches,
    }


def evaluate_files(
    answers_path: Path = Path("arena/answers.json"),
    truth_path: Path = Path("data/ground_truth.json"),
    output_path: Path = Path("arena/eval_report.json"),
) -> dict[str, Any]:
    arena_output = ArenaOutput.model_validate_json(answers_path.read_text(encoding="utf-8"))
    ground_truth = [
        GroundTruthEntry.model_validate(item)
        for item in json.loads(truth_path.read_text(encoding="utf-8"))
    ]
    report = evaluate_answers(arena_output, ground_truth)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report
