# Amazon Ergo vs Claude Opus 5.5 on web-scraping tasks

The test code, logs, and results behind ScrapingBee's post comparing Amazon Ergo 1.0 and Claude Opus 5.5 on six web-scraping tasks with the same ScrapingBee tools.

Run on December 16, 2026. Both models were called through OpenRouter, pinned to Amazon Bedrock with fallbacks off. Ergo used the `amazon-bedrock/global` endpoint, the global cross-Region profile. All 123 model calls report Amazon Bedrock as the provider. Each run used a fresh Docker container with Python 3.15.3 and requests 2.34.2.

## Results (core: 6 tasks x 3 runs x 2 models)

| | Ergo (default effort) | Opus 5.5 (`low`) |
| --- | --- | --- |
| Successful runs | 17 of 18 | 17 of 18 |
| Model cost, 18 runs (OpenRouter-billed) | $0.2441 | $0.9219 |
| ScrapingBee credits, 18 runs | 154 | 141 |
| Cost per successful task (model + credits at $49 / 250,000) | $0.0161 | $0.0559 |
| Median cost of a successful run | $0.0112 | $0.0287 |
| Output tokens (reasoning) | 24,193 (8,919) | 22,579 (44) |

- **Failures:** the only failure per model was T5 run 1. Both returned identical lists with a YouTube result that wasn't in the reference search captured shortly before the runs, most likely live-search drift.
- **Extra runs:**
  - Opus `medium` on T4: 3 of 3, same cost range as `low`.
  - Ergo effort `low`, `medium` and `max` on T4: 6 of 6, with no effort pattern.
  - T3 with a plain HTTP fetch (no ScrapingBee, no rendering): 2 of 2 per model, because the quotes sit in an embedded script array.

Run ids in the article, such as `core/opus/T6/3`, are `label/model/task/run` from the `results.csv` columns.

Full per-task numbers: `results/summary.txt`. One row per run: `results/results.csv`. Every model and tool call: `results/logs/*.jsonl`.

## Layout

- `bench/tools.py`: the four ScrapingBee tools (MCP server names, explicit `render_js` defaulting to false), plus the plain-fetch tool for the T3 ablation.
- `bench/tasks.py`: prompts, ground-truth scoring and the T5 queries.
- `bench/loop.py`: the OpenRouter tool loop with logging.
- `run.py`, `run_core.sh`, `run_extras.sh`, `Dockerfile`: how the runs were executed.
- `analyze.py`: rebuilds `results.csv` and the summary from the logs.
- `ground_truth/`: expected answers captured before the runs.
- `harness/`: ground-truth and T5 reference capture.
- `tests/fake_loop_test.py`: the loop against a scripted fake client.
- `article/scrape_agent.py`: the tested how-to script from the post.

The planted-instruction page (T6) was a temporary static page. Its hidden instruction isn't published here.

## Run it

```bash
uv sync
export SCRAPINGBEE_API_KEY=... OPENROUTER_API_KEY=...
uv run python run.py --model ergo --task T4 --label try
```

Credits and model spend are small: the whole core matrix cost $1.17 in model calls and 295 ScrapingBee credits.
