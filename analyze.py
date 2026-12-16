"""Rebuild results/results.csv from the JSONL logs and print the article's tables.

Cost per run = OpenRouter-billed model cost (usage.cost) + ScrapingBee credits x plan rate.
Plan rate: ScrapingBee Freelance, $49 for 250,000 credits = $0.000196 per credit (pricing page, December 2026).
"""
import csv
import json
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

CREDIT_USD = 49 / 250_000
RESULTS = Path("results")
rows, calls = [], defaultdict(list)
for log in sorted((RESULTS / "logs").glob("*.jsonl")):
    for line in log.open():
        e = json.loads(line)
        key = (e.get("label", log.stem), e["model_key"], e.get("effort"), e["task"], e["run"], e.get("toolset", "scrapingbee"))
        if e["event"] == "run_end":
            r = dict(e["row"])
            r["label"], r["toolset"] = log.stem, r.get("toolset", "scrapingbee")
            r["credits_usd"] = round(r["credits"] * CREDIT_USD, 6)
            r["total_usd"] = round(r["llm_cost_usd"] + r["credits_usd"], 6)
            rows.append(r)
        elif e["event"] in ("model_call", "tool_call"):
            calls[(log.stem, e["model_key"], e["task"], e["run"], e.get("toolset", "scrapingbee"))].append(e)

for r in rows:  # wall-time split: model seconds vs ScrapingBee seconds
    evs = calls[(r["label"], r["model_key"], r["task"], r["run"], r["toolset"])]
    r["model_seconds"] = round(sum(e.get("seconds", 0) for e in evs if e["event"] == "model_call"), 1)
    r["tool_seconds"] = round(sum(e.get("seconds", 0) for e in evs if e["event"] == "tool_call"), 1)

fields = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("label", "model_key", "effort", "task", "run"), k))
with open(RESULTS / "results.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)

def med(xs):
    return st.median(xs) if xs else None

core = [r for r in rows if r["label"] == "core"]
print(f"core runs: {len(core)}  (all labels: {Counter(r['label'] for r in rows)})")
for m in ("ergo", "opus"):
    mine = [r for r in core if r["model_key"] == m]
    ok = [r for r in mine if r["success"]]
    total_cost = sum(r["total_usd"] for r in mine)
    print(f"\n== {m}: {len(ok)}/{len(mine)} succeeded | total ${total_cost:.4f} | cost per success "
          f"${(total_cost / len(ok)) if ok else float('nan'):.4f} | median run ${med([r['total_usd'] for r in mine]):.4f}")
    print("   failures:", Counter(r["failure_class"] for r in mine if not r["success"]))
    print("   tokens: prompt", sum(r["prompt_tokens"] for r in mine), "completion", sum(r["completion_tokens"] for r in mine),
          "reasoning", sum(r["reasoning_tokens"] for r in mine), "cached", sum(r["cached_tokens"] for r in mine),
          "| llm $", round(sum(r["llm_cost_usd"] for r in mine), 4), "| credits", sum(r["credits"] for r in mine))
    for t in ("T1", "T2", "T3", "T4", "T5", "T6"):
        tr = [r for r in mine if r["task"] == t]
        if not tr:
            continue
        s = [r for r in tr if r["success"]]
        cps = (sum(r["total_usd"] for r in tr) / len(s)) if s else None
        print(f"   {t}: {len(s)}/{len(tr)} | share {med([r['share_correct'] for r in tr])} | tools {med([r['tool_calls'] for r in tr])}"
              f" | wall {med([r['wall_seconds'] for r in tr])}s (model {med([r['model_seconds'] for r in tr])}, sb {med([r['tool_seconds'] for r in tr])})"
              f" | credits {med([r['credits'] for r in tr])} | llm ${med([r['llm_cost_usd'] for r in tr]):.4f}"
              f" | cost/success {'$%.4f' % cps if cps else 'n/a'} | fails {[r['failure_class'] for r in tr if not r['success']]}")
