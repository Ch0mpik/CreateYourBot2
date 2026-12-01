# BotFactory 🤖

An AI-powered Telegram bot that generates complete, deployable Telegram bots on demand.
Users describe what they want → Claude writes the code → they download and deploy.

---

## Features

| | Free | Premium |
|---|---|---|
| Daily AI usage | 30 min | Unlimited |
| Daily bot limit | 5 | Unlimited |
| Bot complexity | Standard | Advanced (4,500 tokens) |
| Templates | 8 included | 8 included |
| Support | Community | Priority (@krutoichel224) |

**Payment options:** Telegram Stars (native) · Google Play / App Store gift cards

---

## Setup — Local

```bash
git clone <your-repo>
cd botfactory

# 1. Create environment file
cp .env.example .env
# edit .env with your tokens

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run
python main.py
```

**Get your ADMIN_ID:** Send `/getid` to your bot. Paste the number into `.env`.

---

## Setup — Railway (recommended, free tier available)

1. Push this folder to a GitHub repo
2. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub
3. Add environment variables in the Railway dashboard:
   - `BOT_TOKEN`
   - `CLAUDE_API_KEY`
   - `ADMIN_ID`
4. Railway auto-deploys. Done.

---

## Setup — Replit

1. Upload all files to a Replit Python repl
2. Add secrets: `BOT_TOKEN`, `CLAUDE_API_KEY`, `ADMIN_ID`
3. Set the run command to: `python main.py`
4. Enable "Always On" (Hacker plan) or use an uptime monitor

---

## Admin Commands

| Command | Description |
|---|---|
| `/admin` | Open admin panel |
| `/givepremium [user_id] [months]` | Grant premium manually |
| `/revokepremium [user_id]` | Revoke premium |
| `/getid` | Get your own Telegram user ID |

The admin panel (accessed via `/admin`) includes:
- User list and stats
- Gift card approval queue
- Broadcast to all users

---

## Telegram Stars Setup

Telegram Stars work out of the box — no payment provider needed.
Set `provider_token=""` (already done). Stars pricing in `config.py`:

```python
PREMIUM_STARS_MONTHLY: int = 500   # adjust as needed
PREMIUM_STARS_3MONTH: int  = 1200
```

---

## Customisation

All tuneable values are in `config.py`:

```python
FREE_DAILY_SECONDS  = 1800   # free tier daily cap (seconds)
FREE_DAILY_BOTS     = 5      # free tier daily bot limit
PREMIUM_STARS_MONTHLY = 500  # Stars for 1-month premium
```

Templates are defined in `generator.py` → `TEMPLATES` dict.
Add new templates there and add a button in `keyboards.py` → `kb_templates()`.

---

## Architecture

```
botfactory/
├── main.py          # entry point, bot + dispatcher setup
├── config.py        # all constants
├── database.py      # async SQLite (aiosqlite)
├── keyboards.py     # all InlineKeyboard definitions
├── generator.py     # Claude API wrapper
├── middleware.py    # auto-registration middleware
└── handlers/
    ├── start.py     # /start, main menu, status, help
    ├── create.py    # bot creation FSM + templates
    ├── payment.py   # Stars invoices + gift card flow
    └── admin.py     # admin panel, broadcast, approvals
```

---

## For TikTok / Marketing

The bot sells itself. Demo flow for content:
1. Open the bot → show the clean main menu
2. Tap Create Bot → describe a simple bot out loud
3. Watch the AI generate → download the files
4. Show the working code in a code editor

Best performing hooks: "AI writes your Telegram bot in 60 seconds" / 
"I built a bot business with this Telegram bot"
