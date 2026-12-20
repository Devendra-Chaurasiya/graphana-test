"""Standard text inference estimates in USD per million tokens."""
import math
import os
import re

# Normal input, cached input, cache writes, output. See https://developers.openai.com/api/docs/pricing
CHAT = {
    "gpt-6-luna": (0.10, 0.01, 0.125, 0.50),
    "gpt-6-sol": (2.00, 0.20, 2.50, 10.00),
}
EMBED = {"text-embedding-3-small": 0.02, "text-embedding-ada-002": 0.10}
DEFAULT = os.getenv("OPENAI_MODEL", "gpt-6-luna")


def override(key):
    try:
        value = float(os.getenv(key + "_USD_PER_MILLION", ""))
        return value if math.isfinite(value) and value >= 0 else None
    except ValueError:
        return None


def rates(model):
    key = re.sub(r"-[0-9]{4}-[0-9]{2}-[0-9]{2}$", "", model)
    if model == DEFAULT:
        incoming, outgoing = override("INPUT"), override("OUTPUT")
        if incoming is not None and outgoing is not None:
            return incoming, incoming, incoming, outgoing
    return CHAT.get(key)


def record_chat(stats, model, usage):
    table = rates(model)
    stats["chat_model"] = model if table else "other"
    if table is None:
        total(stats)
        return
    incoming, cached, write, outgoing = table
    n = usage["input_tokens"]
    details = usage.get("input_tokens_details") or {}
    hits = min(n, details.get("cached_tokens") or 0)
    writes = min(n-hits, details.get("cache_write_tokens") or details.get("cache_creation_tokens") or 0)
    long = n > 272000 and not (model == DEFAULT and override("INPUT") is not None and override("OUTPUT") is not None)
    charge = ((n-hits-writes)*incoming + hits*cached + writes*write) * (2 if long else 1)
    charge += usage["output_tokens"] * outgoing * (1.5 if long else 1)
    stats["chat_usd"] = stats.get("chat_usd", 0) + charge / 1e6
    total(stats)


def record_embedding(stats, model, count):
    stats["embedding_model"] = model
    price = override("EMBED") if model == "text-embedding-3-small" else None
    stats["embedding_usd"] = stats.get("embedding_usd", 0) + count * (EMBED[model] if price is None else price) / 1e6
    total(stats)


def total(stats):
    stats["unpriced"] = stats.get("chat_model") == "other"
    if stats["unpriced"]:
        stats.pop("usd", None)
    else:
        stats["usd"] = stats.get("chat_usd", 0) + stats.get("embedding_usd", 0)
