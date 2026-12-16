"""Per-million-token prices used for cost per run (USD, global cross-Region profiles, us-east-1 source).

Ergo: Bedrock model card for Amazon Ergo-1.0, read 2026-12-15.
Opus: AWS Price List API, AmazonBedrockFoundationModels, us-east-1, read 2026-12-15
      (USE1-MP:USE1_*_global_standard). Billed through AWS Marketplace.
Cache write = 5-minute TTL (Opus) / 30-minute TTL (Ergo), the TTLs the default cachePoint uses.
"""
PRICES = {
    "global.amazon.ergo-1.0": {"input": 1.00, "output": 3.00, "cache_read": 0.03, "cache_write": 1.25},
    "global.anthropic.claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00},
}


def llm_cost(model_id, usage):
    p = PRICES[model_id]
    return (usage.get("inputTokens", 0) * p["input"] + usage.get("outputTokens", 0) * p["output"]
            + usage.get("cacheReadInputTokens", 0) * p["cache_read"]
            + usage.get("cacheWriteInputTokens", 0) * p["cache_write"]) / 1_000_000
