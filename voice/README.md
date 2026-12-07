# Orvello Voice (FastAPI)

The AI agent (English by default, Urdu optional) that calls COD customers to confirm their order. In this first version the
"call" happens in the browser (microphone + speaker), so no Twilio/Plivo is needed.

## 1. Voice pipeline

```
Browser mic ──getUserMedia──▶ AudioWorklet (48 kHz → 16 kHz PCM16, 20 ms frames, RMS)
   │                              │ client VAD: 1 s of silence = end of turn
   │                              ▼
   │                   WebSocket  /ws/call?token=…            (binary audio + JSON events)
   │                              ▼
   │                   FastAPI CallSession
   │                     ├─ faster-whisper (local)    speech → Urdu text        target ~300 ms
   │                     ├─ LangGraph agent (Groq)    decides the next line     target ~600 ms
   │                     └─ ElevenLabs (stream)       text → PCM16 16 kHz        target ~400 ms to first audio
   │                              ▼
   └──── Web Audio API plays chunks as they arrive ◀── WebSocket
```

* **Barge-in:** if the customer talks over the agent for ~300 ms, the browser stops playback and
  sends `interrupt`; the server cancels the TTS stream and listens.
* **Lets the customer finish:** a turn only ends after 1 s of silence. If the customer starts
  talking again while the agent is still thinking, the browser sends `speech_start`; the server drops
  the half-made reply and transcribes both parts together. "Wait / one second" gets "Sure, take your
  time." and is not counted as a failed answer.
* **Echo:** anything the mic captured while the agent was speaking is dropped. Use headphones.
* The order page shows the measured STT / LLM / TTS times after every turn.

The wire protocol is documented at the top of [app/session.py](app/session.py).

## 2. Conversation

A LangGraph state machine ([app/agent/graph.py](app/agent/graph.py)). Every customer turn runs:
`understand` (LLM classifies the reply) → `decide` (deterministic, picks the next line).
Fixed lines in [app/agent/script.py](app/agent/script.py) say the amount and address, so the LLM can never get them wrong.

```
greet (short sentences, 0.35 s pause between them, so the customer can cut in):
  "Hi Ahmed, this is Noor Lifestyle. ‖ You ordered AirFlow TWS Earbuds, 4,698 rupees, cash on delivery. ‖
   We'll deliver it to House 12, Street 4, Johar Town, Lahore. ‖ Shall I confirm your order?"
   │
   ▼ confirm_order ──yes / thank you / theek hai / haan ji──────────────▶ ✅ confirmed   (one turn)
   ├─ explicit cancel ("cancel", "nahi chahiye") ───────────────────────▶ ❌ cancelled
   ├─ bare "no" ─▶ "Cancel the order, or change the delivery address?"
   ├─ change address ─▶ collect_address ─▶ read back ─▶ yes ────────────▶ ✅ confirmed (+ new address)
   ├─ change phone number ─▶ "I can't change it on this call — use Contact us on our website" ─▶ carry on
   ├─ busy, call later ─────────────────────────────────────────────────▶ 🔁 callback
   ├─ "I didn't order" ─────────────────────────────────────────────────▶ ⚠ wrong_number
   ├─ question (delivery time, returns, "what's my address?") ─▶ short answer + ask again
   ├─ "wait" / cut-off sentence ─▶ "Sure, I'm listening."   (not counted as unclear)
   └─ unclear ×2 ───────────────────────────────────────────────────────▶ ⚠ unreachable
```

* **Never asks twice:** once the customer agrees, the call ends with the confirmation.
* **Saved immediately:** the outcome is written to Laravel the moment it's decided, while the goodbye plays.
* **English, Urdu and Roman Urdu:** Whisper detects each reply's language and the agent answers in it
  (`CUSTOMER_LANGUAGE=auto`). The call only switches back to English for a full English sentence, since Urdu
  speakers mix in English words. Replies Whisper mislabels (Chinese/Devanagari output) are re-transcribed as Urdu.
* **Addresses:** the LLM writes new addresses in English letters and fixes obvious speech-to-text misspellings
  ("Zafar Galuni near Pilal Masjid" → "Zafar Colony near Bilal Masjid"), then reads them back. Laravel tidies every
  address (one line, no repeated parts).

`confirmed` / `cancelled` update the order in Laravel, together with a new address if one was given
(logged as `address:updated`). Every call also logs `call:started` and
`call:ended` (with outcome, duration and full transcript) to the order's activity.

**Without a Groq key** (or if a Groq call fails twice) the agent uses a keyword fallback (Urdu script, Roman Urdu,
English) so the call never stalls; with a key it uses `GROQ_MODEL` through LangChain structured output (JSON schema).

**Groq free plan:** 8,000 tokens/min and 1,000 requests/day for `gpt-oss-20b`. A turn uses ~1,000–1,500 tokens, so one
call at a time is fine; several calls in parallel need Groq's paid tier.

## 3. Architecture

```
            ┌──────────────────────── Next.js (orvello/) ────────────────────────┐
 Browser ──▶│ Storefront · Dashboard · Server Actions · /api/orders            │
    │       └──────┬────────────────────────────┬──────────────────────────────┘
    │              │ REST (Bearer dashboard token, server only)
    │              ▼                            │ signs a 10-min call token (HMAC, VOICE_CALL_SECRET)
    │       ┌─────────────── Laravel (backend/) ─┐   │
    │       │ catalog · orders · status · events │   │
    │       └──────────────┬─────────────────────┘   │
    │                      │ MySQL                   │
    │                      ▼                         │
    │                 [ orvello DB ]                   │
    │                      ▲                         │
    │                      │ REST (dashboard token)  │
    │       ┌──────────────┴──── FastAPI (voice/) ───▼┐
    └──WS──▶│ /ws/call · faster-whisper · LangGraph   │──▶ Groq API
            │ · ElevenLabs                            │──▶ ElevenLabs API
            └─────────────────────────────────────────┘
```

* The browser only ever gets a short-lived **call token** for one order; the Laravel dashboard
  token stays on the Next.js and voice servers.
* The voice service checks the WebSocket `Origin` against `ALLOWED_ORIGINS`.
* Real phone calls later: replace the browser leg with a Twilio/Plivo media stream — STT, the
  LangGraph agent, TTS and the Laravel integration stay the same.

## Setup

Python 3.11+ (tested on 3.14).

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt
copy .env.example .env            # fill in the values (see below)
uvicorn app.main:app --port 8001
```

| Variable | |
|---|---|
| `CALL_LANGUAGE` | Language of the opening line: `en` (default) or `ur` |
| `CUSTOMER_LANGUAGE` | `auto` (default): detect each reply (English / Urdu / Roman Urdu) and answer in it · `en` · `ur` |
| `VOICE_GENDER` | `male` / `female`, so Urdu verbs match the voice |
| `GROQ_API_KEY` | Groq key for the LangGraph brain (and cloud STT fallback). Empty = keyword fallback |
| `GROQ_MODEL` | `openai/gpt-oss-20b` — 10/10 on `scripts/bench_llm.py`, median ~650 ms |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` | Voice output. Empty = text-only replies. Default voice: Roger (`CwhRBWXzGAHq8TQ4Fs17`, male, premade). `VOICE_GENDER` keeps Urdu verbs matching the voice |
| `ELEVENLABS_MODEL` | `eleven_flash_v2_5` — fastest first audio (~300 ms) and Urdu understood 98–100% in round-trip tests |
| `STT_PROVIDER` | `auto` (local faster-whisper, else Whisper on Groq) · `faster-whisper` · `groq` |
| `GROQ_STT_MODEL` | `whisper-large-v3` (the `-turbo` variant truncated long Urdu sentences in tests) |
| `WHISPER_MODEL` | Local model, `small` by default. `medium`/`large-v3` are far more accurate for Urdu but need a fast CPU or a GPU |

**ElevenLabs free plan:** only voices already in your account (premade) work through the API.
Voice Library voices — including the Urdu ones (Reva, Saira…) and "professional" voices like Mark —
return `402 paid_plan_required`. Amounts are spelled out in Urdu words before speaking, because
voices misread digits ("4,698").

| `ORVELLO_DASHBOARD_TOKEN` | Same as `backend/.env` |
| `CALL_TOKEN_SECRET` | Same as `VOICE_CALL_SECRET` in `orvello/.env.local` |

Measured on real English calls (Groq Whisper + gpt-oss-20b + flash v2.5): STT ~250–360 ms,
LLM ~430–790 ms, first audio ~280–330 ms → the agent starts answering ~1.1–1.5 s after the end-of-turn signal.

`GET /health` shows whether speech recognition loaded, which brain is active and whether voice output is on.

### Windows note

faster-whisper's engine (ctranslate2) needs a current **Microsoft Visual C++ Redistributable**.
With an old one (14.29 and earlier) it crashes while loading the model. Install the latest:
https://aka.ms/vs/17/release/vc_redist.x64.exe. The service loads the model in a child process
first, so a crash shows up as an error in `/health` and the call UI instead of killing the server.

## Tests

```bash
python -m pytest            # conversation paths + full WebSocket call with fakes (no network, no model)
python scripts/bench_stt.py sample.wav ur small   # measure faster-whisper speed on this machine
python scripts/smoke_call.py <order_id>           # real Laravel + voice service, no mic (hangs up)
```
