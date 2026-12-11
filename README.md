# Orvello AI

AI-powered COD order confirmation for Pakistani e-commerce.

**Live demo:** [orvello-ai.vercel.app](https://orvello-ai.vercel.app) (store) · [dashboard](https://orvello-ai.vercel.app/login), the demo account is filled in for you.
The online demo runs the store, the dashboard and the API (Vercel + Neon Postgres) with a month of sample orders and call transcripts that refresh daily. Live AI calls need the voice agent, which runs locally (see below).

| Folder | What | Port |
|---|---|---|
| [`backend/`](backend/README.md) | Laravel 12 API + MySQL: catalog, orders, status, activity | 8000 |
| [`orvello/`](orvello/README.md) | Next.js: storefront + merchant dashboard (incl. the AI call UI) | 3000 |
| [`voice/`](voice/README.md) | FastAPI voice agent: Groq Whisper → LangGraph (OpenAI GPT-6 Luna, Groq backup) → ElevenLabs | 8001 |

## Hosting the demo on Vercel

- `backend/` is the Vercel project **orvello-api** (vercel-php, Neon Postgres). It reads `DATABASE_URL_UNPOOLED` from the Neon integration, and on the first request of a new instance it migrates, seeds an empty database and refreshes demo data older than a day (`App\Support\PrepareDemoDatabase`).
- `orvello/` is the Vercel project **orvello-ai** with `ORVELLO_API_URL`, `ORVELLO_DASHBOARD_TOKEN` (same as the API), `SESSION_SECRET` and `SITE_URL`. Without `VOICE_WS_URL` the call panel explains that live calls are off.

## First-time setup (after cloning)

You need: **PHP 8.2+** with Composer, **Node.js 20.9+**, **Python 3.11+**, and **MySQL** (XAMPP is fine).
In `php.ini` turn on `extension=pdo_mysql`, set `curl.cainfo` / `openssl.cafile` to a CA bundle
([cacert.pem](https://curl.se/docs/caextract.html)) so PHP can reach HTTPS APIs, and raise
`upload_max_filesize` and `post_max_size` to `64M` so call recordings can be saved.

```powershell
git clone https://github.com/saad-dev-1/call-automation.git
cd call-automation

# 1. Backend (Laravel)
cd backend
composer install
copy .env.example .env
php artisan key:generate
# start MySQL in XAMPP, then (answer "yes" if it offers to create the `orvello` database):
php artisan migrate
php artisan db:seed --class=CatalogSeeder     # 5 categories, 15 products
cd ..

# 2. Website + dashboard (Next.js)
cd orvello
npm.cmd ci
copy .env.example .env.local
cd ..

# 3. Voice agent (Python)
cd voice
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
cd ..
```

Then fill in the env files. Secrets are never in the repository, so each person uses their own:

| Setting | Where | What to put |
|---|---|---|
| `ORVELLO_DASHBOARD_TOKEN` | `backend/.env`, `orvello/.env.local`, `voice/.env` | Any long random string, **the same in all three** |
| `VOICE_CALL_SECRET` / `CALL_TOKEN_SECRET` | `orvello/.env.local` / `voice/.env` | Any long random string, the same in both |
| `OPENAI_API_KEY` | `voice/.env` | Paid key from [platform.openai.com](https://platform.openai.com/api-keys): the agent's main brain, **GPT-6 Luna** in fast mode (`OPENAI_MODEL=gpt-6-luna`, `OPENAI_REASONING_EFFORT=none`). Optional: without it Groq is the brain |
| `GROQ_API_KEY` | `voice/.env` | Free key from [console.groq.com](https://console.groq.com): speech-to-text (Whisper large-v3, `STT_PROVIDER=groq`) and the backup brain if Luna fails |
| `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` | `voice/.env` | From [elevenlabs.io](https://elevenlabs.io) (the agent's voice) |
| `WHATSAPP_DRIVER=greenapi`, `GREEN_API_*` | `backend/.env` (and `GREEN_API_*` in `orvello/.env.local` for WhatsApp calls) | Optional, from [green-api.com](https://green-api.com) |
| `STORE_NAME` | `voice/.env` | The store name the agent says on calls |

A random string for the tokens: `php -r "echo bin2hex(random_bytes(24));"`

**The agent's brain (LLM).** Every customer reply is understood by an LLM through LangChain structured output, in
this order: **OpenAI GPT-6 Luna** (if `OPENAI_API_KEY` is set) → **Groq** `gpt-oss-20b` (if `GROQ_API_KEY` is set) →
keyword rules, so a call never stalls when an API fails or hits a limit. `LLM_PROVIDER=groq` in `voice/.env` makes Groq
the main one again. `GET http://127.0.0.1:8001/health` shows the active brain (`"llm": "openai:gpt-6-luna"`).
To compare the two on real replies (speed and accuracy): `cd voice; .\.venv\Scripts\python.exe scripts\compare_llm.py`.
Nothing runs on the laptop itself: speech-to-text, the LLM and the voice are all APIs.

## Run everything

1. MySQL running (XAMPP), database `orvello`
2. `cd backend; php artisan serve --host=127.0.0.1 --port=8000`
3. `cd voice; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001`
4. `cd orvello; npm.cmd run dev`
5. Optional, WhatsApp: `cd backend; php artisan whatsapp:run` (see below)

Or start steps 2–5 at once, each in its own window (MySQL must already be running):
`powershell -ExecutionPolicy Bypass -File .\start-all.ps1`

Then open http://localhost:3000 for the store and http://localhost:3000/dashboard for the dashboard
(demo sign-in `demo@orvello.ai` / `orvello-demo`). Open an order and press **Start AI call** (browser test) or
**Call on WhatsApp**.

## WhatsApp confirmation

When an order is placed the customer gets two WhatsApp messages from the store: the items with quantities, the
total and the delivery address; then "reply 1 to confirm, 2 to cancel" with how to change the address or phone
number:

```
UPDATE
Address: House no, street, area
City: Your city
Phone: 03XXXXXXXXX
```

- **1 / 2** (or everyday words: *haan, theek hai, ok, cancel, nahi…*) confirms or cancels the order.
- **UPDATE** with only the lines to change updates the order, and the order and new address are sent again. Any
  other wording does not change anything; the customer is told what went wrong.
- **No reply after 15 minutes**: a reminder says the store will call in 30 minutes and that an unconfirmed order is
  put on hold or cancelled. The order then shows under *Calls due* for the AI call.
- **No decision after 3 calls**: the order goes on hold and the customer is told on WhatsApp.
- Confirmed or cancelled on the AI call or in the dashboard: the customer gets the confirmation in the same chat.

The dashboard shows the whole conversation on the order page, and replies appear in the notification bell.

Setup (free): make an instance on [green-api.com](https://green-api.com) (Developer plan: up to 3 chats), link a
**spare** WhatsApp number by scanning its QR code (GREEN-API is unofficial; don't risk the store's main number),
then set in `backend/.env`:

```
WHATSAPP_DRIVER=greenapi
GREEN_API_URL=https://XXXX.api.greenapi.com    # the instance's apiUrl
GREEN_API_INSTANCE_ID=...
GREEN_API_TOKEN=...
```

and keep `php artisan whatsapp:run` running: it sends queued messages, reads replies and sends reminders (no
public URL needed). Checkout only queues the messages, so placing an order never waits on WhatsApp.

**WhatsApp calls** (the dashboard's **Call on WhatsApp** button) use GREEN-API Calls (beta), which the free
Developer plan does not include: the call fails with `callsDial failed (403): Method is not allowed. Upgrade your
tariff plan`. Upgrade the instance's plan to use it; messages keep working on the free plan, and **Start AI call**
tests the same agent in the browser at no cost. The customer's number must be a different one from the number
linked to the instance.

## Demo data

```bash
cd backend && php artisan demo:reset
```

Seeds a month of activity ending now: 36 orders, 35 AI calls with English and Urdu transcripts, a retry that is
due, a flagged and a blocked customer, and three fresh orders to make a live call on. Run it again before each
demo: it replaces only demo data (`source = demo`) and keeps orders you placed yourself. `--all` wipes everything.
Seeded calls have transcripts but no audio; a call you make from the dashboard is recorded.

## Dashboard sign-in

The dashboard has one account, set in `orvello/.env.local`. With `DEMO_PASSWORD` unset it is the open demo account
`demo@orvello.ai` / `orvello-demo`, shown on the login page. Set `DEMO_EMAIL`, `DEMO_PASSWORD` and `SESSION_SECRET`
before putting the demo online if it should be private.

Shared secrets — keep these in sync:

| Secret | backend/.env | orvello/.env.local | voice/.env |
|---|---|---|---|
| Dashboard API token | `ORVELLO_DASHBOARD_TOKEN` | `ORVELLO_DASHBOARD_TOKEN` | `ORVELLO_DASHBOARD_TOKEN` |
| Call token secret | — | `VOICE_CALL_SECRET` | `CALL_TOKEN_SECRET` |
