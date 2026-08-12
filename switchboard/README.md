# Switchboard

A self-hosted chat app in the shape of Claude/ChatGPT/Gemini — streaming replies,
markdown + code highlighting, chat history — but the "brain" is whichever free
API key you give it (Groq, Google AI Studio/Gemini, Cerebras). It auto-routes
each message to a small fast model or a bigger one based on how hard the
question looks, so simple stuff answers almost instantly and harder stuff gets
more horsepower.

## How it works

- **Backend** (`backend/`): a small FastAPI server. One `/api/chat` route
  streams tokens over SSE; one `/api/status` route reports which providers
  have keys configured.
- **Frontend** (`frontend/`): plain HTML/CSS/JS, no build step. It's served
  directly by FastAPI, so there's only one thing to run.
- **Providers**: Groq, Gemini, and Cerebras all expose an OpenAI-compatible
  `/chat/completions` endpoint, so one small client wrapper (`openai` SDK +
  a different `base_url`) talks to all three. Adding a fourth provider later
  is a ~5-line addition to `backend/config.py`, not a new integration.
- **Routing**: each provider defines a `fast` / `balanced` / `complex` model.
  In **Auto** mode, `backend/router.py` looks at your message (length,
  keywords like "explain in detail" or "debug", code fences, etc.) and picks
  a tier — no extra API call, so it adds ~0ms. You can also pin a tier or a
  specific provider from the top bar.

## Quick start

**1. Get at least one free API key** (30 seconds each, no card required):

| Provider | Get a key |
|---|---|
| Groq | https://console.groq.com/keys |
| Gemini | https://aistudio.google.com/apikey |
| Cerebras (optional) | https://cloud.cerebras.ai |

**2. Configure**

```bash
cd backend
cp .env.example .env
# open .env and paste in your key(s)
```

**3. Install & run**

```bash
pip install -r requirements.txt
python main.py
```

**4. Open** http://localhost:8000

That's it — no database, no frontend build step.

## Project structure

```
switchboard/
├── backend/
│   ├── main.py          # FastAPI app, SSE streaming, provider fallback
│   ├── config.py         # providers, models, tiers, system prompt
│   ├── router.py          # auto-routing heuristic
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js             # chat state, streaming fetch, markdown render
└── README.md
```

## Notes on the free tiers

- All three providers rate-limit free keys (requests/minute and
  tokens/minute). If one is throttled or down, Switchboard automatically
  retries your message on the next configured provider before giving up —
  you'll see which one actually answered in the small tag under each reply.
- Model names on free tiers change fairly often as providers retire/add
  models. If you get a "model not found" error, check the links at the top
  of `backend/config.py` and swap in a current model id — everything else
  keeps working.
- Conversations are stored in your browser's `localStorage`, not on the
  server, so they're private to your machine and survive restarts. Only the
  last 24 messages of a conversation are sent to the model on each turn
  (`MAX_HISTORY_MESSAGES` in `config.py`) to keep token usage in check.

## Extending it

**Add another OpenAI-compatible provider** (e.g. OpenRouter, Together,
Mistral, DeepSeek): add one entry to `PROVIDERS` in `backend/config.py` with
its `base_url`, an env var name for the key, and its fast/balanced/complex
model ids. Nothing else in the codebase needs to change.

**Smarter routing**: `classify_complexity()` in `router.py` is a plain
heuristic. A natural upgrade is to have it make one quick call to a fast
model (e.g. Groq's 8B model) asking it to output a single word — more
accurate, at the cost of a couple hundred ms of latency.

**Persistence across devices**: swap the `localStorage` calls in `app.js`
for calls to a couple of new backend routes backed by SQLite — the streaming
and routing logic don't need to change.
