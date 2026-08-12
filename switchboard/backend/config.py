"""
Central config: providers, models, and tiers.

All three providers below speak the OpenAI /chat/completions wire format,
so the whole app only needs the `openai` SDK pointed at different
base_urls -- no provider-specific client libraries required.

Model IDs drift over time (providers add/retire models every few months).
If a request 404s on "model not found", the fix is almost always: open the
provider's model list link below and swap the id here.

  Groq models     -> https://console.groq.com/docs/models
  Gemini models   -> https://ai.google.dev/gemini-api/docs/models
  Cerebras models -> https://inference-docs.cerebras.ai/models
"""

import os

# Cost estimates per 1M tokens (in USD)
COSTS = {
    "groq": {
        "llama-3.1-8b-instant": {"input": 0.05, "output": 0.05},
        "llama-3.3-70b-versatile": {"input": 0.59, "output": 0.79},
        "openai/gpt-oss-120b": {"input": 2.00, "output": 2.00},
    },
    "gemini": {
        "gemini-3.5-flash": {"input": 0.075, "output": 0.30},
    },
    "cerebras": {
        "llama3.1-8b": {"input": 0.10, "output": 0.10},
        "llama3.1-70b": {"input": 0.60, "output": 0.60},
        "qwen-3-32b": {"input": 0.20, "output": 0.20},
    },
}

SYSTEM_PROMPT = (
    "You are Switchboard, a helpful, direct AI assistant. Give clear, "
    "accurate, well-organized answers. Use markdown (headings, lists, code "
    "blocks) when it genuinely aids clarity, but don't pad responses with "
    "throat-clearing or filler. Get to the point."
)

# Only the last N messages are sent to the model on every turn, so a long
# chat doesn't silently balloon your token usage (and free-tier rate limits).
MAX_HISTORY_MESSAGES = 24

# Tried in this order when provider="auto" or when the preferred provider
# has no key set / fails mid-request.
# Groq is first because it has the best free tier limits
PROVIDER_PRIORITY = ["groq", "gemini"]

PROVIDERS = {
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "get_key_url": "https://console.groq.com/keys",
        "color": "#FF7A45",
        "tiers": {
            "fast": "llama-3.1-8b-instant",
            "balanced": "llama-3.3-70b-versatile",
            "complex": "openai/gpt-oss-120b",
        },
    },
    "gemini": {
        "label": "Gemini",
        # Google's official OpenAI-compatible endpoint.
        # Docs: https://ai.google.dev/gemini-api/docs/openai
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "api_key_env": "GEMINI_API_KEY",
        "get_key_url": "https://aistudio.google.com/apikey",
        "color": "#4FA8FF",
        "tiers": {
            "fast": "gemini-3.5-flash",
            "balanced": "gemini-3.5-flash",
            # Gemini Pro is paid-only on the free tier, so "complex" here
            # stays on Flash. Swap in "gemini-2.5-flash" if your account
            # has it and you want the newer model.
            "complex": "gemini-3.5-flash",
        },
    },
}


def is_enabled(provider_key: str) -> bool:
    return bool(os.environ.get(PROVIDERS[provider_key]["api_key_env"]))

def calculate_cost(provider: str, model: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate cost based on token usage."""
    if provider not in COSTS or model not in COSTS[provider]:
        return 0.0
    
    costs = COSTS[provider][model]
    input_cost = (input_tokens / 1_000_000) * costs["input"]
    output_cost = (output_tokens / 1_000_000) * costs["output"]
    return input_cost + output_cost

# Custom providers storage
CUSTOM_PROVIDERS = {}
