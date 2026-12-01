# handlers/start.py — /start, main menu, status, help
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command

from database import get_daily_usage, is_premium as check_premium, get_user
from keyboards import kb_main_menu, kb_back
from config import FREE_DAILY_SECONDS, FREE_DAILY_BOTS

router = Router()

WELCOME = """\
🤖 *BotFactory* — AI-Powered Bot Builder

Describe what you want. I write the code.
Complete, deployable Python bots — delivered in seconds.

━━━━━━━━━━━━━━━━
🎁 *Free* — 30 min/day · 5 bots/day
⚡ *Premium* — Unlimited · advanced bots · priority AI

What are we building?
"""


@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(WELCOME, reply_markup=kb_main_menu())


@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery):
    await callback.message.edit_text(WELCOME, reply_markup=kb_main_menu())
    await callback.answer()


@router.callback_query(F.data == "my_status")
async def cb_my_status(callback: CallbackQuery):
    uid = callback.from_user.id
    premium = await check_premium(uid)
    secs_used, bots_today = await get_daily_usage(uid)
    user = await get_user(uid)

    if premium:
        tier_line = "⚡ *Premium* member"
        quota_line = "✨ Unlimited generation"
        from database import get_user as _gu
        u = await _gu(uid)
        expire = u.get("premium_until", "—") if u else "—"
        expire_line = f"📅 Expires: `{expire}`"
    else:
        remaining_s = max(0, FREE_DAILY_SECONDS - secs_used)
        remaining_b = max(0, FREE_DAILY_BOTS - bots_today)
        tier_line = "🎁 *Free* plan"
        quota_line = (
            f"⏱ Used today: {secs_used // 60} min · {bots_today} bots\n"
            f"🕐 Remaining: {remaining_s // 60} min · {remaining_b} bots"
        )
        expire_line = "🔒 [Upgrade for unlimited →]"

    total = user.get("total_bots", 0) if user else 0
    uname = callback.from_user.username or "N/A"

    text = (
        f"📊 *Your Status*\n\n"
        f"👤 @{uname}\n"
        f"{tier_line}\n\n"
        f"{quota_line}\n"
        f"{expire_line}\n\n"
        f"🤖 Total bots created: *{total}*"
    )
    await callback.message.edit_text(text, reply_markup=kb_back())
    await callback.answer()


@router.callback_query(F.data == "help")
async def cb_help(callback: CallbackQuery):
    text = """\
❓ *How BotFactory Works*

1️⃣ Tap **Create Bot**
2️⃣ Describe what your bot should do — the more detail, the better
3️⃣ Hit **Generate** — AI writes complete Python code
4️⃣ Download `main.py` + `requirements.txt`
5️⃣ Deploy anywhere: Railway, Replit, VPS, your laptop

━━━━━━━━━━━━━━━━
🛠 *What I can build:*
• FAQ, welcome & moderation bots
• Store / catalogue bots with cart
• Reminder & scheduler bots
• Poll, quiz & leaderboard bots
• Crypto price & alert bots
• Support ticket bots
• Anything you can describe

━━━━━━━━━━━━━━━━
⚡ *Premium advantages:*
• Unlimited daily usage
• Larger, more complex bots
• Faster AI processing
• Advanced templates
• Priority support

Questions? DM @krutoichel224
"""
    await callback.message.edit_text(text, reply_markup=kb_back())
    await callback.answer()


@router.message(Command("getid"))
async def cmd_getid(message: Message):
    await message.answer(f"Your Telegram ID: `{message.from_user.id}`")
