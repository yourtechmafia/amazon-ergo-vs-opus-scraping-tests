"""Run benchmark runs and append one row per run to results/results.csv.

uv run python run.py --model ergo --task T4 --runs 1 [--effort low] [--label pilot]
"""
import argparse, csv, json, sys
from datetime import datetime, timezone
from pathlib import Path

from bench.loop import OpenRouter, run_once

RESULTS = Path("results"); RESULTS.mkdir(exist_ok=True)
ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True, choices=["ergo", "opus"])
ap.add_argument("--task", required=True, choices=["T1", "T2", "T3", "T4", "T5", "T6"])
ap.add_argument("--runs", type=int, default=1)
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--effort")
ap.add_argument("--label", default="core")
ap.add_argument("--toolset", default="scrapingbee", choices=["scrapingbee", "raw"])
args = ap.parse_args()

reference = None
if args.task == "T5":
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ref = RESULTS / f"t5_reference_{day}.json"
    if not ref.exists():
        sys.exit(f"Capture today's T5 reference first: uv run python harness/t5_reference.py ({ref} missing)")
    reference = json.loads(ref.read_text())

client = OpenRouter()
log_path = RESULTS / "logs" / f"{args.label}.jsonl"
log_path.parent.mkdir(parents=True, exist_ok=True)
csv_path = RESULTS / f"runs_{args.label}.csv"  # results.csv is rebuilt from the JSONL logs
for i in range(args.start, args.start + args.runs):
    with open(log_path, "a") as log:
        row = run_once(client, args.model, args.task, i, log, effort=args.effort, reference=reference, toolset=args.toolset)
    row["label"] = args.label
    new = not csv_path.exists()
    with open(csv_path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if new:
            w.writeheader()
        w.writerow(row)
    print(json.dumps({k: row[k] for k in ("model_key", "effort", "task", "run", "success", "failure_class", "share_correct",
                                         "tool_calls", "turns", "credits", "llm_cost_usd", "prompt_tokens", "completion_tokens",
                                         "reasoning_tokens", "cached_tokens", "wall_seconds", "providers")}))
    if row["llm_cost_usd"] > 5:  # brief's ceiling: stop and report if any run tops $5
        sys.exit(f"STOP: run cost ${row['llm_cost_usd']:.2f} exceeds the $5 ceiling")
