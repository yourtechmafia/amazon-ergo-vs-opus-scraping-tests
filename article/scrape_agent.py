import json
import os
import sys

import requests

MODELS = {  # both served by Amazon Bedrock through OpenRouter
    "ergo": {"model": "amazon/ergo-1.0", "provider": {"order": ["amazon-bedrock/global"], "allow_fallbacks": False}},
    "opus": {"model": "anthropic/claude-opus-5.5", "provider": {"order": ["amazon-bedrock"], "allow_fallbacks": False},
             "reasoning": {"effort": "low"}, "cache_control": {"type": "ephemeral"}},
}
TOOLS = [{"type": "function", "function": {
    "name": "get_page_text",
    "description": "Fetch a public page with ScrapingBee and return its main content as markdown.",
    "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
}}]


def get_page_text(url):
    resp = requests.get(
        "https://app.scrapingbee.com/api/v1/",
        headers={"Authorization": f"Bearer {os.environ['SCRAPINGBEE_API_KEY']}"},
        params={"url": url, "return_page_markdown": "true", "mode": "auto", "max_cost": "25"},
        timeout=150,
    )
    print(f"  get_page_text {url} -> {resp.status_code}, {resp.headers.get('Spb-auto-cost')} credits")
    return resp.text


messages = [{"role": "user", "content": sys.argv[2]}]
for turn in range(10):
    reply = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
        json={**MODELS[sys.argv[1]], "messages": messages, "tools": TOOLS,
              "max_tokens": 16000, "usage": {"include": True}},
        timeout=600,
    ).json()
    message = reply["choices"][0]["message"]
    messages.append(message)  # keep reasoning_details unmodified
    print(f"turn {turn + 1}: ${reply['usage']['cost']:.4f}, {reply['provider']}")
    if not message.get("tool_calls"):
        print(message["content"])
        break
    for call in message["tool_calls"]:
        args = json.loads(call["function"]["arguments"])
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": get_page_text(**args)})
