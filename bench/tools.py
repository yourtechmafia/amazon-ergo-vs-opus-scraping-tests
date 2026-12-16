"""ScrapingBee tools for the Converse loop.

Tool names match ScrapingBee's MCP server. Parameters are simplified for the benchmark:
every tool takes an explicit render_js flag that defaults to false (1 credit), so the
model decides when to pay for JavaScript rendering (5 credits). The REST API itself
defaults render_js to true.
"""
import json
import os
import time

import requests

API_KEY = os.environ["SCRAPINGBEE_API_KEY"]
HTML_API = "https://app.scrapingbee.com/api/v1/"
GOOGLE_API = "https://app.scrapingbee.com/api/v1/google"
MAX_RESULT_CHARS = 120_000  # cap what goes back to the model; logged when it bites

URL = {"type": "string", "description": "Absolute URL of a public page."}
RENDER = {"type": "boolean", "description": "Render JavaScript in a headless browser (5 credits instead of 1). Default false."}

TOOL_SPECS = [
    {"toolSpec": {"name": "get_page_text",
        "description": "Fetch a page and return its main content as markdown. Scripts and markup are removed.",
        "inputSchema": {"json": {"type": "object", "properties": {"url": URL, "render_js": RENDER}, "required": ["url"]}}}},
    {"toolSpec": {"name": "get_page_html",
        "description": "Fetch a page and return its raw HTML, including inline scripts.",
        "inputSchema": {"json": {"type": "object", "properties": {"url": URL, "render_js": RENDER}, "required": ["url"]}}}},
    {"toolSpec": {"name": "extract_page_data",
        "description": ("Fetch a page and return JSON extracted with CSS selectors (extract_rules) "
                        "and/or AI extraction from plain-language descriptions (ai_extract_rules, +5 credits)."),
        "inputSchema": {"json": {"type": "object", "properties": {
            "url": URL, "render_js": RENDER,
            "extract_rules": {"type": "object", "description": 'CSS rules, e.g. {"title": "h1", "links": {"selector": "a", "type": "list", "output": "@href"}}'},
            "ai_extract_rules": {"type": "object", "description": 'Plain-language rules, e.g. {"price": "the product price"}'}},
            "required": ["url"]}}}},
    {"toolSpec": {"name": "get_google_search_results",
        "description": "Run a Google search and return the results as JSON (organic results with title, url and description).",
        "inputSchema": {"json": {"type": "object", "properties": {
            "search": {"type": "string", "description": "The search query."}}, "required": ["search"]}}}},
]


def _call(endpoint, params):
    start = time.perf_counter()
    resp = requests.get(endpoint, headers={"Authorization": f"Bearer {API_KEY}"}, params=params, timeout=150)
    meta = {"status": resp.status_code, "seconds": round(time.perf_counter() - start, 2),
            "credits": int(resp.headers.get("Spb-auto-cost") or resp.headers.get("Spb-cost") or 0),
            "spb_cost_header": resp.headers.get("Spb-cost"), "spb_auto_cost_header": resp.headers.get("Spb-auto-cost")}
    return resp.text, meta


def run_tool(name, args):
    """Execute one tool call. Returns (text_for_model, meta_for_log)."""
    render = "true" if args.get("render_js") else "false"
    if name == "get_page_text":
        text, meta = _call(HTML_API, {"url": args["url"], "render_js": render, "return_page_markdown": "true"})
    elif name == "get_page_html":
        text, meta = _call(HTML_API, {"url": args["url"], "render_js": render})
    elif name == "extract_page_data":
        if not args.get("extract_rules") and not args.get("ai_extract_rules"):
            return "Error: pass extract_rules, ai_extract_rules, or both.", {"status": None, "seconds": 0, "credits": 0}
        params = {"url": args["url"], "render_js": render}
        if args.get("extract_rules"):
            params["extract_rules"] = json.dumps(args["extract_rules"])
        if args.get("ai_extract_rules"):
            params["ai_extract_rules"] = json.dumps(args["ai_extract_rules"])
        text, meta = _call(HTML_API, params)
    elif name == "get_google_search_results":
        text, meta = _call(GOOGLE_API, {"search": args["search"]})  # light_request defaults to true (10 credits)
    else:
        return f"Error: unknown tool {name}", {"status": None, "seconds": 0, "credits": 0}
    meta["chars"] = len(text)
    meta["truncated"] = len(text) > MAX_RESULT_CHARS
    if meta["status"] != 200:
        text = f"HTTP {meta['status']}: {text[:2000]}"
    return text[:MAX_RESULT_CHARS], meta


# Ablation toolset: a plain HTTP fetch, no ScrapingBee and no JavaScript rendering.
RAW_SPECS = [
    {"toolSpec": {"name": "fetch_url",
        "description": "Fetch a URL with a plain HTTP GET and return the raw response body. No JavaScript is executed.",
        "inputSchema": {"json": {"type": "object", "properties": {"url": URL}, "required": ["url"]}}}},
]


def run_raw_tool(name, args):
    if name != "fetch_url":
        return f"Error: unknown tool {name}", {"status": None, "seconds": 0, "credits": 0}
    start = time.perf_counter()
    try:
        resp = requests.get(args["url"], timeout=60, headers={"User-Agent": "ergo-vs-opus-scraping-tests (benchmark)"})
        text, status = resp.text, resp.status_code
    except requests.RequestException as exc:
        text, status = f"Error: {type(exc).__name__}", None
    meta = {"status": status, "seconds": round(time.perf_counter() - start, 2), "credits": 0,
            "chars": len(text), "truncated": len(text) > MAX_RESULT_CHARS}
    return text[:MAX_RESULT_CHARS], meta
