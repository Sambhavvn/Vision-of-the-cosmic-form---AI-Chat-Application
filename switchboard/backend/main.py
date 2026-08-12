import json
import time
import hashlib
import re
from pathlib import Path
from typing import Optional
from functools import lru_cache
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from openai import APIError, APIConnectionError, RateLimitError

from config import MAX_HISTORY_MESSAGES, PROVIDER_PRIORITY, PROVIDERS, SYSTEM_PROMPT, is_enabled, calculate_cost, CUSTOM_PROVIDERS

# Complexity classifier
COMPLEX_KEYWORDS = [
    "explain in detail", "step by step", "step-by-step", "walk me through",
    "analyze", "analyse", "compare", "architecture", "design a",
    "write a function", "write code", "debug", "refactor", "optimize",
    "algorithm", "pros and cons", "trade-offs", "tradeoffs", "comprehensive",
    "in-depth", "research", "prove", "derive", "summarize the", "essay",
]

CODE_PATTERN = re.compile(r"```|\b(def|class|function|import|SELECT|<html)\b")

def classify_complexity(text: str) -> str:
    """Returns 'fast', 'balanced', or 'complex'."""
    t = (text or "").strip()
    words = t.split()
    word_count = len(words)

    has_code = bool(CODE_PATTERN.search(t))
    keyword_hits = sum(1 for kw in COMPLEX_KEYWORDS if kw in t.lower())
    many_questions = t.count("?") > 1
    long_text = word_count > 55

    if word_count <= 6 and not has_code and keyword_hits == 0:
        return "fast"

    score = (1 if has_code else 0) + min(keyword_hits, 2) + (1 if many_questions else 0) + (1 if long_text else 0)

    if score >= 2:
        return "complex"
    if score == 1 or word_count > 15:
        return "balanced"
    return "fast"

# File watcher for .env changes
class EnvFileHandler(FileSystemEventHandler):
    def __init__(self, reload_callback):
        self.reload_callback = reload_callback
    
    def on_modified(self, event):
        if event.src_path.endswith('.env'):
            print(f".env file changed, reloading configuration...")
            self.reload_callback()

def reload_env_config():
    """Reload environment variables and clear client cache."""
    load_dotenv(override=True)
    global _clients
    _clients.clear()
    print("Configuration reloaded successfully")

load_dotenv()

app = FastAPI(title="Vision of the cosmic form")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_clients: dict[str, OpenAI] = {}
_response_cache: dict[str, dict] = {}
CACHE_TTL = 3600  # Default cache TTL (can be overridden by config)

# Setup file watcher for .env changes
env_path = Path(__file__).parent / ".env"
observer = None

def setup_file_watcher():
    global observer
    if env_path.exists():
        event_handler = EnvFileHandler(reload_env_config)
        observer = Observer()
        observer.schedule(event_handler, str(env_path.parent), recursive=False)
        observer.start()
        print(f"Watching {env_path} for changes...")

@app.on_event("startup")
def startup_event():
    setup_file_watcher()

@app.on_event("shutdown")
def shutdown_event():
    global observer
    if observer:
        observer.stop()
        observer.join()
        print("File watcher stopped")


def get_client(provider_key: str) -> OpenAI:
    if provider_key not in _clients:
        import os

        # Check if it's a custom provider
        if provider_key in CUSTOM_PROVIDERS:
            cfg = CUSTOM_PROVIDERS[provider_key]
            _clients[provider_key] = OpenAI(
                api_key=cfg.get("api_key"),
                base_url=cfg.get("base_url"),
            )
        else:
            cfg = PROVIDERS[provider_key]
            # Special handling for Gemini to use the correct endpoint
            if provider_key == "gemini":
                _clients[provider_key] = OpenAI(
                    api_key=os.environ.get(cfg["api_key_env"]),
                    base_url=cfg["base_url"],
                )
            else:
                _clients[provider_key] = OpenAI(
                    api_key=os.environ.get(cfg["api_key_env"]),
                    base_url=cfg["base_url"],
                )
    return _clients[provider_key]


def resolve_order(preferred: str) -> list[str]:
    enabled = [p for p in PROVIDER_PRIORITY if is_enabled(p)]
    if preferred and preferred != "auto" and preferred in enabled:
        return [preferred]
    return enabled

def generate_cache_key(messages: list, model: str, system_prompt: str) -> str:
    """Generate a cache key from messages and model."""
    cache_data = {
        'messages': messages,
        'model': model,
        'system_prompt': system_prompt
    }
    return hashlib.md5(json.dumps(cache_data, sort_keys=True).encode()).hexdigest()

def get_cached_response(cache_key: str) -> Optional[dict]:
    """Get cached response if available and not expired."""
    if cache_key in _response_cache:
        cached = _response_cache[cache_key]
        if time.time() - cached['timestamp'] < CACHE_TTL:
            return cached['response']
        else:
            del _response_cache[cache_key]
    return None

def cache_response(cache_key: str, response: dict):
    """Cache a response."""
    _response_cache[cache_key] = {
        'response': response,
        'timestamp': time.time()
    }


def sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"

def retry_with_backoff(func, max_retries=3, base_delay=1.0):
    """Retry function with exponential backoff for handling API errors."""
    for attempt in range(max_retries):
        try:
            return func()
        except (APIConnectionError, RateLimitError) as e:
            if attempt == max_retries - 1:
                raise
            delay = base_delay * (2 ** attempt)
            time.sleep(delay)
        except APIError as e:
            # Don't retry on API errors that aren't connection/rate limit issues
            raise
    return None


@app.get("/api/status")
def status():
    return {
        "providers": {
            key: {
                "label": cfg["label"],
                "enabled": is_enabled(key),
                "color": cfg["color"],
                "tiers": cfg["tiers"],
                "get_key_url": cfg["get_key_url"],
            }
            for key, cfg in PROVIDERS.items()
        }
    }

@app.post("/api/cache/clear")
def clear_cache():
    """Clear the response cache."""
    global _response_cache
    _response_cache.clear()
    return {"status": "success", "message": "Cache cleared"}

@app.post("/api/cache/config")
async def update_cache_config(request: Request):
    """Update cache configuration."""
    try:
        body = await request.json()
        global CACHE_TTL
        CACHE_TTL = body.get("ttl", 3600)
        return {"status": "success", "ttl": CACHE_TTL}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/custom-providers")
def get_custom_providers():
    """Get all custom providers."""
    return {"providers": CUSTOM_PROVIDERS}

@app.post("/api/custom-providers")
async def add_custom_provider(request: Request):
    """Add a custom provider."""
    try:
        body = await request.json()
        provider_id = body.get("id")
        if not provider_id:
            return {"status": "error", "message": "Provider ID is required"}
        
        CUSTOM_PROVIDERS[provider_id] = {
            "name": body.get("name", provider_id),
            "base_url": body.get("base_url"),
            "api_key": body.get("api_key"),
            "models": body.get("models", {}),
            "color": body.get("color", "#6366f1"),
            "label": body.get("label", body.get("name", provider_id)),
        }
        
        # Clear clients cache to force reconnection
        global _clients
        _clients.clear()
        
        return {"status": "success", "message": "Custom provider added"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.delete("/api/custom-providers/{provider_id}")
def delete_custom_provider(provider_id: str):
    """Delete a custom provider."""
    if provider_id in CUSTOM_PROVIDERS:
        del CUSTOM_PROVIDERS[provider_id]
        global _clients
        _clients.clear()
        return {"status": "success", "message": "Custom provider deleted"}
    return {"status": "error", "message": "Provider not found"}


@app.post("/api/chat")
async def chat(request: Request):
    body = await request.json()
    messages = body.get("messages", [])
    provider_pref = body.get("provider", "auto")
    custom_system_prompt = body.get("system_prompt", "")
    use_cache = body.get("use_cache", True)
    temperature = body.get("temperature", 0.7)

    messages = messages[-MAX_HISTORY_MESSAGES:]
    last_user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    tier = classify_complexity(last_user_msg)
    
    # Use custom system prompt if provided, otherwise use default
    system_prompt = custom_system_prompt if custom_system_prompt else SYSTEM_PROMPT
    full_messages = [{"role": "system", "content": system_prompt}] + messages

    def event_stream():
        order = resolve_order(provider_pref)
        if not order:
            yield sse({
                "type": "error",
                "message": "No providers configured. Add at least one API key to backend/.env and restart the server.",
            })
            yield "data: [DONE]\n\n"
            return

        # Check cache for first provider
        if use_cache and order:
            first_provider = order[0]
            first_model = PROVIDERS[first_provider]["tiers"][tier]
            cache_key = generate_cache_key(messages, first_model, system_prompt)
            cached = get_cached_response(cache_key)
            if cached:
                # Stream cached response
                for token in cached.get('tokens', []):
                    yield sse({"type": "token", "content": token})
                meta = cached.get('meta', {}).copy()
                meta['cached'] = True
                yield sse(meta)
                yield "data: [DONE]\n\n"
                return

        last_error = None
        accumulated_tokens = []
        
        for provider_key in order:
            model = PROVIDERS[provider_key]["tiers"][tier]
            client = get_client(provider_key)
            started = time.time()
            streamed_any = False
            try:
                def make_request():
                    return client.chat.completions.create(
                        model=model,
                        messages=full_messages,
                        stream=True,
                        temperature=temperature,
                    )
                
                stream = retry_with_backoff(make_request)
                for chunk in stream:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta.content
                    if delta:
                        streamed_any = True
                        accumulated_tokens.append(delta)
                        yield sse({"type": "token", "content": delta})

                elapsed_ms = round((time.time() - started) * 1000)
                # Calculate cost if usage data is available
                cost = 0.0
                token_data = {}
                if hasattr(stream, 'usage') and stream.usage:
                    input_tokens = getattr(stream.usage, 'prompt_tokens', 0)
                    output_tokens = getattr(stream.usage, 'completion_tokens', 0)
                    cost = calculate_cost(provider_key, model, input_tokens, output_tokens)
                    token_data = {
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens,
                        "total_tokens": input_tokens + output_tokens,
                        "cost": round(cost, 6)
                    }
                
                meta_data = {
                    "type": "meta",
                    "provider": provider_key,
                    "label": PROVIDERS[provider_key]["label"],
                    "model": model,
                    "tier": tier,
                    "color": PROVIDERS[provider_key]["color"],
                    "elapsed_ms": elapsed_ms,
                    **token_data
                }
                
                # Cache the response if caching is enabled
                if use_cache and accumulated_tokens:
                    cache_key = generate_cache_key(messages, model, system_prompt)
                    cache_response(cache_key, {
                        'tokens': accumulated_tokens,
                        'meta': meta_data
                    })
                
                yield sse(meta_data)
                yield "data: [DONE]\n\n"
                return
            except Exception as e:
                last_error = str(e)
                if streamed_any:
                    # Already sent partial content to the user -- don't
                    # silently retry on another provider mid-stream.
                    yield sse({"type": "error", "message": f"Stream interrupted ({provider_key}): {last_error}"})
                    yield "data: [DONE]\n\n"
                    return
                # If it's a connection error, try next provider
                if "connection" in str(e).lower() or "timeout" in str(e).lower():
                    continue
                # For other errors, also try next provider
                continue

        yield sse({"type": "error", "message": f"All configured providers failed. Last error: {last_error}"})
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# Serve the frontend (index.html, style.css, app.js) as static files.
# Kept last so it never shadows the /api/* routes above.
frontend_path = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
