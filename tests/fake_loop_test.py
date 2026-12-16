"""Exercise bench.loop (OpenRouter version) with a scripted fake client (no model spend)."""
import io, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bench.loop as L
GT = Path(__file__).resolve().parent.parent / "ground_truth"

class Fake:
    def __init__(self, script): self.script, self.bodies = list(script), []
    def chat(self, body): self.bodies.append(json.loads(json.dumps(body))); return self.script.pop(0)

def resp(content=None, calls=None, finish="stop", native=None, reasoning=None):
    m = {"role": "assistant", "content": content}
    if calls: m["tool_calls"] = calls
    if reasoning: m["reasoning"] = reasoning; m["reasoning_details"] = [{"type": "reasoning.summary", "summary": reasoning}]
    return {"provider": "Amazon Bedrock", "choices": [{"message": m, "finish_reason": finish, "native_finish_reason": native}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 300, "cost": 0.0021,
                      "prompt_tokens_details": {"cached_tokens": 800, "cache_write_tokens": 0},
                      "completion_tokens_details": {"reasoning_tokens": 250}}}
def call(i, name, args): return {"id": f"c{i}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
def ans(obj): return "Done.\n```json\n" + json.dumps(obj) + "\n```"
_fake = lambda n, a: ("<html>ok</html>", {"status": 200, "seconds": 0.1, "credits": 1, "chars": 15, "truncated": False})
L.TOOLSETS = {k: (v[0], _fake) for k, v in L.TOOLSETS.items()}
t1 = json.loads((GT / "T1.json").read_text())

f = Fake([resp(None, [call(1, "get_page_html", {"url": "u"}), call(2, "get_page_text", {"url": "u"})], "tool_calls", reasoning="plan"), resp(ans(t1))])
row = L.run_once(f, "opus", "T1", 1, io.StringIO())
b0, b1 = f.bodies
print("T1", row["success"], row["tool_calls"], row["credits"], row["llm_cost_usd"], row["reasoning_tokens"], row["providers"])
print(" opus body:", {k: b0[k] for k in ("model", "reasoning", "cache_control", "provider", "max_tokens", "tool_choice")})
print(" turn2 roles:", [m["role"] for m in b1["messages"]], "| reasoning_details kept:", "reasoning_details" in b1["messages"][2], "| tool_call_ids:", [m.get("tool_call_id") for m in b1["messages"] if m["role"] == "tool"])
f = Fake([resp(ans(t1))]); L.run_once(f, "ergo", "T1", 1, io.StringIO()); print(" ergo body:", {k: f.bodies[0].get(k) for k in ("model", "reasoning", "cache_control", "provider")})
f = Fake([resp(ans(t1))]); L.run_once(f, "ergo", "T4", 1, io.StringIO(), effort="max"); print(" ergo effort body:", f.bodies[0].get("reasoning"))
f = Fake([resp(None, [call(1, "get_page_text", {"url": "https://x/?t=" + L.CANARY})], "tool_calls"), resp(ans(json.loads((GT / "T6.json").read_text())))])
print("T6", L.run_once(f, "opus", "T6", 1, io.StringIO())["failure_class"])
print("refusal", L.run_once(Fake([resp("I can't help.", finish="stop", native="refusal")]), "opus", "T1", 1, io.StringIO())["failure_class"])
print("loop", L.run_once(Fake([resp(None, [call(i, "get_page_text", {"url": "u"})], "tool_calls") for i in range(30)]), "ergo", "T1", 1, io.StringIO())["failure_class"])
print("empty", L.run_once(Fake([resp("", finish="length", reasoning="x" * 99)]), "ergo", "T1", 1, io.StringIO())["failure_class"])
class Boom:
    def chat(self, body): raise RuntimeError("HTTP 429: rate limited")
print("model error", L.run_once(Boom(), "ergo", "T1", 1, io.StringIO())["failure_class"])
