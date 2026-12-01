# config.py — all tuneable values in one place
import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN: str        = os.environ["BOT_TOKEN"]
CLAUDE_API_KEY: str   = os.environ["CLAUDE_API_KEY"]

# Admin
ADMIN_USERNAME: str   = "krutoichel224"
ADMIN_ID: int         = int(os.getenv("ADMIN_ID", "0"))

# Bot's Telegram @username — shown in TikTok requirements
BOT_USERNAME: str     = os.getenv("BOT_USERNAME", "YourBotUsername")

# CryptoPay API key — get from @CryptoBot → My Apps → Create App
CRYPTOPAY_API_KEY: str = os.getenv("CRYPTOPAY_API_KEY", "")

# Free tier
FREE_DAILY_SECONDS: int = 1800
FREE_DAILY_BOTS: int    = 5

# Telegram Stars pricing
PREMIUM_STARS_MONTHLY: int = 500
PREMIUM_STARS_3MONTH: int  = 1200

# AI
CLAUDE_MODEL: str       = "claude-sonnet-4-6"
FREE_MAX_TOKENS: int    = 2500
PREMIUM_MAX_TOKENS: int = 4500

# Crypto plans — days=0 means lifetime
CRYPTO_PLANS: dict = {
    "2weeks":   {"days": 14, "usd": 5.00,  "label": "2 Weeks"},
    "1month":   {"days": 30, "usd": 10.00, "label": "1 Month"},
    "lifetime": {"days":  0, "usd": 30.00, "label": "Lifetime"},
}

# TikTok promo tiers — ordered highest first
TIKTOK_TIERS: list[tuple[int, int, str]] = [
    (20_000, 30, "1 Month"),
    (15_000, 25, "25 Days"),
    (10_000, 14, "14 Days"),
    ( 5_000,  3, "3 Days"),
    ( 3_000,  1, "1 Day"),
]
