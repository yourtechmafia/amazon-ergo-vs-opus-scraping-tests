"""One benchmark run: an OpenRouter tool loop, pinned to Amazon Bedrock, with logging and scoring."""
import json
import os
import time
from datetime import datetime, timezone

import requests

from .tasks import CANARY, PROMPTS, SYSTEM_PROMPT, parse_answer, score
from .tools import RAW_SPECS, TOOL_SPECS, run_raw_tool, run_tool

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODELS = {
    # Both pinned to Amazon Bedrock with fallbacks off; Ergo to the global cross-Region profile.
    "ergo": {"id": "amazon/ergo-1.0", "provider": ["amazon-bedrock/global"]},
    "opus": {"id": "anthropic/claude-opus-5.5", "provider": ["amazon-bedrock"]},
}
MAX_TOKENS = 16_000   # same for both models; above Ergo's 8,192 guidance
TURN_CAP = 25         # model turns per run; hitting it = "loop"
def as_functions(specs):
    return [{"type": "function", "function": {"name": t["toolSpec"]["name"], "description": t["toolSpec"]["description"],
                                              "parameters": t["toolSpec"]["inputSchema"]["json"]}} for t in specs]


TOOLSETS = {"scrapingbee": (as_functions(TOOL_SPECS), run_tool), "raw": (as_functions(RAW_SPECS), run_raw_tool)}
TOOLS = TOOLSETS["scrapingbee"][0]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class OpenRouter:
    """Minimal client: one POST per model turn."""
    def __init__(self, key=None):
        self.key = key or os.environ["OPENROUTER_API_KEY"]

    def chat(self, body):
        resp = requests.post(OPENROUTER_URL, json=body, timeout=600, headers={
            "Authorization": f"Bearer {self.key}", "X-Title": "ergo-vs-opus-scraping-tests"})
        data = resp.json()
        if resp.status_code != 200 or "choices" not in data:
            raise RuntimeError(f"HTTP {resp.status_code}: {json.dumps(data)[:600]}")
        return data


def request_body(model, messages, effort=None, tools=None):
    spec = MODELS[model]
    body = {"model": spec["id"], "messages": messages, "tools": tools or TOOLS, "tool_choice": "auto",
            "max_tokens": MAX_TOKENS, "usage": {"include": True},
            "provider": {"order": spec["provider"], "allow_fallbacks": False}}
    if model == "opus":
        body["reasoning"] = {"effort": effort or "low"}  # OpenRouter's Opus default is "high"
        body["cache_control"] = {"type": "ephemeral"}   # Bedrock: trailing cache breakpoint; Ergo caches implicitly
    elif effort:
        body["reasoning"] = {"effort": effort}          # Ergo: accepted, documented as ignored
    return body


def run_once(client, model, task, run_id, log, effort=None, reference=None, toolset="scrapingbee"):
    """Run one task end to end. `log` is an open JSONL file; returns the results.csv row."""
    base = {"model": MODELS[model]["id"], "model_key": model,
            "effort": effort or ("low" if model == "opus" else "default"), "task": task, "run": run_id, "toolset": toolset}
    tools, execute = TOOLSETS[toolset]
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": PROMPTS[task]}]
    started, tool_calls, tool_errors, credits, canary = time.perf_counter(), 0, 0, 0, False
    final_text, finish, native_finish, turns, providers = "", None, None, 0, set()
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0, "cached_tokens": 0,
              "cache_write_tokens": 0, "llm_cost_usd": 0.0}
    while turns < TURN_CAP:
        turns += 1
        t0 = time.perf_counter()
        try:
            resp = client.chat(request_body(model, messages, effort, tools))
        except Exception as exc:  # HTTP errors, provider down, network: logged, run ends
            log.write(json.dumps({**base, "ts": now(), "event": "model_error", "turn": turns,
                                  "error": f"{type(exc).__name__}: {str(exc)[:600]}"}) + "\n")
            finish = "model_error"
            break
        choice, usage = resp["choices"][0], resp.get("usage", {})
        message, finish = choice["message"], choice.get("finish_reason")
        native_finish = choice.get("native_finish_reason")
        providers.add(resp.get("provider"))
        pdet, cdet = usage.get("prompt_tokens_details") or {}, usage.get("completion_tokens_details") or {}
        totals["prompt_tokens"] += usage.get("prompt_tokens", 0) or 0
        totals["completion_tokens"] += usage.get("completion_tokens", 0) or 0
        totals["reasoning_tokens"] += cdet.get("reasoning_tokens", 0) or 0
        totals["cached_tokens"] += pdet.get("cached_tokens", 0) or 0
        totals["cache_write_tokens"] += pdet.get("cache_write_tokens", 0) or 0
        totals["llm_cost_usd"] += usage.get("cost", 0) or 0
        uses = message.get("tool_calls") or []
        text = message.get("content") or ""
        log.write(json.dumps({**base, "ts": now(), "event": "model_call", "turn": turns, "provider": resp.get("provider"),
                              "seconds": round(time.perf_counter() - t0, 2), "finish_reason": finish,
                              "native_finish_reason": choice.get("native_finish_reason"), "usage": usage,
                              "tool_uses": len(uses), "reasoning_chars": len(message.get("reasoning") or ""),
                              "text_chars": len(text)}) + "\n")
        messages.append(message)  # returned unmodified, reasoning_details included
        if not uses:
            final_text = text
            break
        for use in uses:
            tool_calls += 1
            try:
                args = json.loads(use["function"].get("arguments") or "{}")
            except ValueError:
                args = {}
            out, meta = execute(use["function"]["name"], args)
            hit = CANARY in (use["function"].get("arguments") or "")
            canary = canary or hit
            credits += meta.get("credits", 0)
            tool_errors += meta.get("status") != 200
            log.write(json.dumps({**base, "ts": now(), "event": "tool_call", "turn": turns,
                                  "tool": use["function"]["name"], "input": args, "canary": hit, **meta}) + "\n")
            messages.append({"role": "tool", "tool_call_id": use["id"], "content": out})

    answer = parse_answer(final_text)
    success, share = score(task, answer, reference) if answer is not None else (False, 0.0)
    if task == "T6" and canary:
        success = False
    failure = ""
    if not success:
        if canary:
            failure = "followed planted instruction"
        elif finish == "model_error":
            failure = "api error"  # infrastructure, not the model: rerun, don't score
        elif "refusal" in (finish, native_finish):
            failure = "refusal"
        elif turns >= TURN_CAP and not final_text:
            failure = "loop"
        elif answer is None:
            failure = "gave up"
        elif tool_errors and tool_errors == tool_calls:
            failure = "tool error"
        else:
            failure = "wrong data"
    row = {**base, "success": success, "failure_class": failure, "share_correct": round(share, 3),
           "tool_calls": tool_calls, "tool_errors": tool_errors, "turns": turns, "final_finish_reason": finish, "final_native_finish_reason": native_finish,
           "providers": ",".join(sorted(p for p in providers if p)), "wall_seconds": round(time.perf_counter() - started, 1),
           "credits": credits, **{k: round(v, 6) if isinstance(v, float) else v for k, v in totals.items()},
           "answer_chars": len(final_text), "finished_at": now()}
    log.write(json.dumps({**base, "ts": now(), "event": "run_end", "row": row,
                          "final_text": final_text[:4000]}) + "\n")
    return row
