# handlers/tiktok.py — TikTok promo campaign: video submissions + promo key redemption
# Language: Python 3.11+ | File: handlers/tiktok.py | Target: aiogram 3.x
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import ADMIN_ID, BOT_USERNAME, TIKTOK_TIERS
from database import (
    is_media_banned,
    save_tiktok_submission,
    get_user_tiktok_submission_count,
    redeem_promo_key,
    grant_premium_days,
)
from keyboards import kb_tiktok_promo, kb_tiktok_cancel, kb_back, kb_main_menu, kb_tiktok_action

router = Router()

# ─── Tier table (readable for the promo page) ────────────────────────────────

def _tier_lines() -> str:
    lines = []
    for views, days, label in TIKTOK_TIERS:
        views_str = f"{views:,}".replace(",", ",")
        lines.append(f"👁 {views_str} views → *{label}* free")
    return "\n".join(lines)


PROMO_TEXT = f"""🎬 *Free Premium via TikTok*

Create a TikTok video about BotFactory and earn free Premium days\\!

📋 *Requirements:*
• Video must be about BotFactory / AI bot building
• @{BOT_USERNAME} must appear in your *bio, video caption, or comments*
• One submission per video — no duplicate links
• All videos are manually reviewed by the team
• ⚠️ Do *not* lie about your view count\\. Submitting false numbers will permanently revoke your media privilege with no appeal\\. No exceptions\\.

📊 *View Tiers:*
{_tier_lines()}

🔑 Once your video is verified you'll receive a redemption key\\. Use *Redeem Key* to activate it\\."""


# ─── FSM states ──────────────────────────────────────────────────────────────

class TikTokState(StatesGroup):
    enter_url   = State()
    enter_views = State()

class RedeemState(StatesGroup):
    enter_key = State()


# ─── Promo landing page ───────────────────────────────────────────────────────

@router.callback_query(F.data == "tiktok_promo")
async def cb_tiktok_promo(callback: CallbackQuery):
    uid = callback.from_user.id
    if await is_media_banned(uid):
        await callback.message.edit_text(
            "🚫 *Media Privilege Revoked*\n\n"
            "Your TikTok submission access has been permanently revoked "
            "due to a previous violation\\.\n\n"
            "Contact @krutoichel224 if you believe this is an error\\.",
            reply_markup=kb_back(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(PROMO_TEXT, reply_markup=kb_tiktok_promo())
    await callback.answer()


# ─── Submission FSM ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "tiktok_submit")
async def cb_tiktok_submit(callback: CallbackQuery, state: FSMContext):
    uid = callback.from_user.id

    if await is_media_banned(uid):
        await callback.answer("Your media privilege has been revoked.", show_alert=True)
        return

    # Cap: max 3 pending/approved submissions in the last 30 days
    count = await get_user_tiktok_submission_count(uid)
    if count >= 3:
        await callback.answer(
            "You've already submitted 3 videos this month. "
            "Wait for existing ones to be reviewed first.",
            show_alert=True,
        )
        return

    await state.set_state(TikTokState.enter_url)
    await callback.message.edit_text(
        "📤 *Submit Your TikTok Video — Step 1 of 2*\n\n"
        "Paste the full link to your TikTok video:\n"
        "_(example: https://www.tiktok.com/@yourname/video/123…)_",
        reply_markup=kb_tiktok_cancel(),
    )
    await callback.answer()


@router.message(TikTokState.enter_url)
async def handle_tiktok_url(message: Message, state: FSMContext):
    url = (message.text or "").strip()

    if url.startswith("/"):
        await state.clear()
        await message.answer("Cancelled.", reply_markup=kb_main_menu())
        return

    # Basic TikTok URL validation
    if "tiktok.com" not in url.lower() or len(url) < 20:
        await message.answer(
            "⚠️ That doesn't look like a TikTok URL\\. "
            "Please paste the full link from TikTok\\.",
            reply_markup=kb_tiktok_cancel(),
        )
        return

    await state.update_data(tiktok_url=url)
    await state.set_state(TikTokState.enter_views)
    await message.answer(
        "📊 *Step 2 of 2 — View Count*\n\n"
        "How many views does the video currently have?\n"
        "_Type just the number — e.g. `12500`_\n\n"
        "⚠️ Be accurate\\. Every submission is verified against the actual video\\.",
        reply_markup=kb_tiktok_cancel(),
    )


@router.message(TikTokState.enter_views)
async def handle_tiktok_views(message: Message, state: FSMContext):
    text = (message.text or "").strip().replace(",", "").replace(".", "")

    if text.startswith("/"):
        await state.clear()
        await message.answer("Cancelled.", reply_markup=kb_main_menu())
        return

    if not text.isdigit():
        await message.answer(
            "⚠️ Please enter just the number — e.g. `15000`",
            reply_markup=kb_tiktok_cancel(),
        )
        return

    views = int(text)
    data  = await state.get_data()
    url   = data.get("tiktok_url", "")
    await state.clear()

    # Determine which tier (if any) they qualify for
    tier_label = "below minimum (3,000 views)"
    for threshold, days, label in TIKTOK_TIERS:
        if views >= threshold:
            tier_label = label
            break

    user = message.from_user
    sub_id = await save_tiktok_submission(
        user.id, user.username or "", url, views
    )

    # Confirm to user
    await message.answer(
        f"✅ *Submission Received \\(#{sub_id}\\)*\n\n"
        f"🔗 URL: {url}\n"
        f"👁 Views reported: *{views:,}*\n"
        f"🏷 Claimed tier: *{tier_label}*\n\n"
        "Our team will review your video\\. "
        "If approved, you'll receive a redemption key here within 24 hours\\.\n\n"
        "🎬 Remember: the video must tag or mention "
        f"@{BOT_USERNAME} in bio, caption, or comments\\.",
        reply_markup=kb_main_menu(),
    )

    # Notify admin
    if ADMIN_ID:
        try:
            uname = user.username or str(user.id)
            await message.bot.send_message(
                ADMIN_ID,
                f"🎬 *New TikTok Submission \\#{sub_id}*\n\n"
                f"User: @{uname} \\(`{user.id}`\\)\n"
                f"Name: {user.full_name}\n"
                f"Views claimed: *{views:,}*\n"
                f"Claimed tier: *{tier_label}*\n"
                f"URL: {url}",
                reply_markup=kb_tiktok_action(sub_id, user.id),
            )
        except Exception:
            pass


# ─── Key redemption ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "redeem_key")
async def cb_redeem_key(callback: CallbackQuery, state: FSMContext):
    await state.set_state(RedeemState.enter_key)
    await callback.message.edit_text(
        "🔑 *Redeem a Promo Key*\n\n"
        "Enter your key — format: `BF\\-XXXX\\-XXXX\\-XXXX`\n\n"
        "_Keys are case\\-insensitive\\._",
        reply_markup=kb_tiktok_cancel(),
    )
    await callback.answer()


@router.message(RedeemState.enter_key)
async def handle_redeem_key(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if text.startswith("/"):
        await state.clear()
        await message.answer("Cancelled.", reply_markup=kb_main_menu())
        return

    uid  = message.from_user.id
    days = await redeem_promo_key(text, uid)
    await state.clear()

    if days is None:
        await message.answer(
            "❌ *Invalid or already used key*\n\n"
            "Double\\-check the key and try again\\. "
            "Keys can only be redeemed once\\.\n\n"
            "Need help? DM @krutoichel224",
            reply_markup=kb_back(),
        )
        return

    await grant_premium_days(uid, days)

    if days >= 30:
        label = "1 month"
    elif days == 25:
        label = "25 days"
    elif days == 14:
        label = "14 days"
    elif days == 3:
        label = "3 days"
    else:
        label = f"{days} day{'s' if days != 1 else ''}"

    await message.answer(
        f"🎉 *Key Redeemed\\!*\n\n"
        f"⚡ *{label}* of Premium has been added to your account\\.\n"
        "Existing Premium is extended if you already have it\\.\n\n"
        "Go build something great\\!",
        reply_markup=kb_main_menu(),
    )
