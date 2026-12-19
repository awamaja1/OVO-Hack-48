"""CLI entry point for OVO Rescue."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ovo_rescue.analyzer import run_arena
from ovo_rescue.dataset import load_deals, write_synthetic_dataset
from ovo_rescue.evaluator import evaluate_files
from ovo_rescue.llm import chat_json, get_provider_chain, list_available_models


def _cmd_check_api(args: argparse.Namespace) -> int:
    chain = get_provider_chain()
    if not chain:
        print("ERROR: No API keys detected in environment or .env", file=sys.stderr)
        return 1
    print("Configured providers (keys hidden):", ", ".join(f"{c.name}:{c.model}" for c in chain))
    primary = chain[0]
    print(f"Probing {primary.name} /models at {primary.base_url} ...")
    models = list_available_models(primary)
    print(f"Found {len(models)} models:")
    for m in models:
        print(f"  - {m}")

    if not args.skip_chat:
        test_model = args.model or primary.model
        target = type(primary)(
            name=primary.name,
            base_url=primary.base_url,
            api_key=primary.api_key,
            model=test_model,
        )
        print(f"\nRunning 1-sentence JSON smoke test with {target.model} ...")
        res = chat_json(
            [
                {"role": "system", "content": "Return strictly valid JSON with keys: status, note."},
                {"role": "user", "content": "Confirm API health in one short sentence."},
            ],
            temperature=0.0,
            max_tokens=1024,
            use_cache=False,
            providers=[target],
        )
        print(
            json.dumps(
                {
                    "provider": res.provider,
                    "model": res.model,
                    "latency_ms": res.latency_ms,
                    "data": res.data,
                },
                indent=2,
            )
        )
    return 0


def _cmd_generate_data(args: argparse.Namespace) -> int:
    deals, truth = write_synthetic_dataset(Path(args.deals), Path(args.truth))
    print(f"Generated {len(deals)} synthetic deals -> {args.deals}")
    print(f"Generated {len(truth)} ground truth labels -> {args.truth}")
    return 0


def _cmd_arena(args: argparse.Namespace) -> int:
    deals = load_deals(Path(args.input))
    print(f"Loaded {len(deals)} deal threads from {args.input}")
    out = run_arena(
        deals,
        output_path=Path(args.output),
        use_cache=not args.no_cache,
        limit=args.limit,
    )
    print(f"\nWrote {len(out.answers)} answers -> {args.output}")
    print(
        f"Summary: stalled={out.summary.stalled_deals}/{out.summary.total_deals}, "
        f"revenue_at_risk=${out.summary.revenue_at_risk_usd:,.0f}, "
        f"provider={out.provider}/{out.model}"
    )
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    report = evaluate_files(
        answers_path=Path(args.answers),
        truth_path=Path(args.truth),
        output_path=Path(args.output),
    )
    print("=== OVO Rescue Evaluation Report ===")
    print(f"Model:                  {report['provider']} / {report['model']}")
    print(f"Cases evaluated:        {report['total_cases']}")
    print(f"Schema valid rate:      {report['schema_valid_rate'] * 100:.1f}%")
    print(f"Stalled binary acc:     {report['stalled_binary_accuracy'] * 100:.1f}% (F1 {report['stalled_binary_f1']:.3f})")
    print(f"Category accuracy:      {report['category_accuracy'] * 100:.1f}% (Macro F1 {report['category_macro_f1']:.3f})")
    print(f"Waiting-on accuracy:    {report['waiting_on_accuracy'] * 100:.1f}%")
    print(f"Avg LLM latency:        {report['avg_latency_ms']:.0f} ms")
    print(f"Mismatches:             {len(report['mismatches'])}")
    for mm in report["mismatches"]:
        print(
            f"  - {mm['deal_id']} ({mm['brand_name']}): "
            f"expected={mm['expected']} | predicted={mm['predicted']}"
        )
    print(f"Saved report -> {args.output}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("ovo_rescue.server:app", host=args.host, port=args.port, reload=args.reload)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="ovo-rescue", description="OVO Rescue — Track 3 AI Teammate")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check-api", help="Verify Adaption AI endpoint and models")
    p_check.add_argument("--skip-chat", action="store_true", help="Only list /models")
    p_check.add_argument("--model", default=None, help="Optional model ID override for smoke test")
    p_check.set_defaults(func=_cmd_check_api)

    p_gen = sub.add_parser("generate-data", help="Generate synthetic OVO Talent deals & ground truth")
    p_gen.add_argument("--deals", default="data/deals.json")
    p_gen.add_argument("--truth", default="data/ground_truth.json")
    p_gen.set_defaults(func=_cmd_generate_data)

    p_arena = sub.add_parser("arena", help="Run hybrid Rescue pipeline and write arena/answers.json")
    p_arena.add_argument("--input", default="data/deals.json")
    p_arena.add_argument("--output", default="arena/answers.json")
    p_arena.add_argument("--no-cache", action="store_true", help="Bypass .cache/llm_cache.json")
    p_arena.add_argument("--limit", type=int, default=None, help="Only process first N deals")
    p_arena.set_defaults(func=_cmd_arena)

    p_eval = sub.add_parser("eval", help="Evaluate arena/answers.json against ground_truth.json")
    p_eval.add_argument("--answers", default="arena/answers.json")
    p_eval.add_argument("--truth", default="data/ground_truth.json")
    p_eval.add_argument("--output", default="arena/eval_report.json")
    p_eval.set_defaults(func=_cmd_eval)

    p_serve = sub.add_parser("serve", help="Start FastAPI executive dashboard")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.add_argument("--reload", action="store_true")
    p_serve.set_defaults(func=_cmd_serve)

    args = parser.parse_args()
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
