# handlers/admin.py — full admin panel
# Language: Python 3.11+ | File: handlers/admin.py | Target: aiogram 3.x
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import (
    get_all_users,
    get_pending_gift_requests,
    resolve_gift_request,
    grant_premium,
    get_pending_tiktok_submissions,
    resolve_tiktok_submission,
    grant_premium_days,
    set_media_ban,
    create_promo_key,
)
from keyboards import kb_admin, kb_back, kb_gift_action, kb_tiktok_action
from config import ADMIN_USERNAME, ADMIN_ID

router = Router()


def _is_admin(user_id: int, username: str) -> bool:
    return user_id == ADMIN_ID or (username or "").lstrip("@") == ADMIN_USERNAME


class BroadcastState(StatesGroup):
    composing = State()


# ─── Admin panel entry ────────────────────────────────────────────────────────

@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not _is_admin(message.from_user.id, message.from_user.username or ""):
        return

    users = await get_all_users()
    premium_n  = sum(1 for u in users if u.get("is_premium"))
    total_bots = sum(u.get("total_bots", 0) for u in users)

    pending_tt = await get_pending_tiktok_submissions()
    tt_badge   = f" 🔴 {len(pending_tt)}" if pending_tt else ""

    text = (
        f"🛠 *Admin Panel*\n\n"
        f"👥 Total users:  *{len(users)}*\n"
        f"⚡ Premium:      *{premium_n}*\n"
        f"🎁 Free:         *{len(users) - premium_n}*\n"
        f"🤖 Total bots:   *{total_bots}*\n"
        f"🎬 TikTok queue:{tt_badge} *{len(pending_tt)} pending*"
    )
    await message.answer(text, reply_markup=kb_admin())


# ─── Stats ────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_stats")
async def cb_stats(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    users = await get_all_users()
    premium_users = [u for u in users if u.get("is_premium")]
    total_bots    = sum(u.get("total_bots", 0) for u in users)
    banned_media  = sum(1 for u in users if u.get("media_banned"))

    from datetime import date
    today   = str(date.today())
    new_today = sum(1 for u in users if (u.get("joined_at") or "")[:10] == today)

    text = (
        f"📊 *Statistics*\n\n"
        f"👥 Total users: *{len(users)}*\n"
        f"🆕 Joined today: *{new_today}*\n"
        f"⚡ Premium: *{len(premium_users)}*\n"
        f"🤖 Total bots created: *{total_bots}*\n"
        f"🚫 Media-banned: *{banned_media}*"
    )
    await callback.message.edit_text(text, reply_markup=kb_back())
    await callback.answer()


# ─── Users list ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_users")
async def cb_users(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    users = await get_all_users()
    lines = ["👥 *Recent Users* (last 20)\n"]
    for u in users[:20]:
        badge = "⚡" if u.get("is_premium") else "🎁"
        if u.get("media_banned"):
            badge += "🚫"
        uname = u.get("username") or str(u["user_id"])
        bots  = u.get("total_bots", 0)
        lines.append(f"{badge} @{uname} — {bots} bots")

    await callback.message.edit_text("\n".join(lines), reply_markup=kb_back())
    await callback.answer()


# ─── Gift card approvals ──────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_gifts")
async def cb_gifts(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    pending = await get_pending_gift_requests()
    if not pending:
        await callback.message.edit_text(
            "🎁 *Gift Card Requests*\n\nNo pending requests.",
            reply_markup=kb_back(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"🎁 *Pending Gift Requests* ({len(pending)})\n\nSending them now…",
        reply_markup=kb_back(),
    )
    await callback.answer()

    for req in pending[:10]:
        await callback.message.answer(
            f"🎁 *Request #{req['id']}*\n\n"
            f"User: @{req['username']} (`{req['user_id']}`)\n"
            f"Code: `{req['card_code']}`\n"
            f"Plan: {req['plan']}\n"
            f"Date: {req['created_at'][:10]}",
            reply_markup=kb_gift_action(req["id"], req["user_id"]),
        )


@router.callback_query(F.data.startswith("gc_approve_"))
async def cb_gc_approve(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    _, _, req_id_str, uid_str = callback.data.split("_", 3)
    request_id = int(req_id_str)
    target_uid = int(uid_str)

    req = await resolve_gift_request(request_id, "approved")
    if not req:
        await callback.answer("Request not found!", show_alert=True)
        return

    months = 3 if "3m" in req.get("plan", "") else 1
    await grant_premium(target_uid, months)

    await callback.message.edit_text(
        f"✅ Request #{request_id} approved — Premium granted ({months}m)."
    )
    await callback.answer("Approved!")

    try:
        await callback.bot.send_message(
            target_uid,
            f"🎉 *Premium Activated!*\n\n"
            f"Your gift card has been verified.\n"
            f"You have *{months * 30} days* of unlimited access — enjoy! ⚡",
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("gc_reject_"))
async def cb_gc_reject(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    _, _, req_id_str, uid_str = callback.data.split("_", 3)
    request_id = int(req_id_str)
    target_uid = int(uid_str)

    await resolve_gift_request(request_id, "rejected")
    await callback.message.edit_text(f"❌ Request #{request_id} rejected.")
    await callback.answer("Rejected.")

    try:
        await callback.bot.send_message(
            target_uid,
            "❌ *Gift Card Rejected*\n\n"
            "We couldn't verify your code.\n"
            "Please contact @krutoichel224 for help.",
        )
    except Exception:
        pass


# ─── Broadcast ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_broadcast")
async def cb_broadcast_start(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    await state.set_state(BroadcastState.composing)
    await callback.message.answer(
        "📢 *Broadcast*\n\nType the message to send to all users:"
    )
    await callback.answer()


@router.message(BroadcastState.composing)
async def handle_broadcast(message: Message, state: FSMContext):
    if not _is_admin(message.from_user.id, message.from_user.username or ""):
        await state.clear()
        return

    await state.clear()
    users  = await get_all_users()
    sent   = failed = 0
    status = await message.answer(f"📢 Sending to {len(users)} users…")

    for u in users:
        if u["user_id"] == message.from_user.id:
            continue
        try:
            await message.bot.send_message(
                u["user_id"],
                f"📢 *Announcement from BotFactory*\n\n{message.text}",
            )
            sent += 1
        except Exception:
            failed += 1

    await status.edit_text(
        f"✅ Broadcast complete\n\nSent: {sent} | Failed: {failed}"
    )


# ─── Manual premium grant ─────────────────────────────────────────────────────

@router.message(Command("givepremium"))
async def cmd_give_premium(message: Message):
    if not _is_admin(message.from_user.id, message.from_user.username or ""):
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("Usage: `/givepremium [user_id] [months=1]`")
        return

    try:
        target = int(parts[1])
        months = int(parts[2]) if len(parts) > 2 else 1
    except ValueError:
        await message.answer("Invalid arguments.")
        return

    await grant_premium(target, months)
    await message.answer(f"✅ Premium ({months}m) granted to `{target}`.")

    try:
        await message.bot.send_message(
            target,
            f"🎉 *Premium Activated!*\n\n"
            f"You've been granted *{months * 30} days* of Premium access. ⚡",
        )
    except Exception:
        pass


@router.message(Command("revokepremium"))
async def cmd_revoke_premium(message: Message):
    if not _is_admin(message.from_user.id, message.from_user.username or ""):
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("Usage: `/revokepremium [user_id]`")
        return

    try:
        target = int(parts[1])
    except ValueError:
        await message.answer("Invalid user ID.")
        return

    import aiosqlite
    async with aiosqlite.connect("botfactory.db") as db:
        await db.execute(
            "UPDATE users SET is_premium = 0, premium_until = NULL WHERE user_id = ?",
            (target,)
        )
        await db.commit()

    await message.answer(f"✅ Premium revoked for `{target}`.")


# ─── Promo key generator ──────────────────────────────────────────────────────

@router.message(Command("genkey"))
async def cmd_genkey(message: Message):
    """
    /genkey [days] — generate a standalone promo key.
    Valid days: 1, 3, 14, 25, 30
    """
    if not _is_admin(message.from_user.id, message.from_user.username or ""):
        return

    parts = message.text.split()
    if len(parts) < 2:
        await message.answer(
            "Usage: `/genkey [days]`\n"
            "Valid: `1` `3` `14` `25` `30`"
        )
        return

    try:
        days = int(parts[1])
    except ValueError:
        await message.answer("Days must be a number.")
        return

    allowed = {1, 3, 14, 25, 30}
    if days not in allowed:
        await message.answer(
            f"Invalid days. Choose from: {', '.join(str(d) for d in sorted(allowed))}"
        )
        return

    if days >= 30:
        label = "1 Month"
    elif days == 25:
        label = "25 Days"
    elif days == 14:
        label = "14 Days"
    elif days == 3:
        label = "3 Days"
    else:
        label = "1 Day"

    key = await create_promo_key(days, label=label)
    await message.answer(
        f"🔑 *Promo Key Generated*\n\n"
        f"`{key}`\n\n"
        f"Duration: *{label}*\n"
        f"Status: unused — single\\-use, never expires"
    )


# ─── TikTok submission queue ──────────────────────────────────────────────────

@router.callback_query(F.data == "admin_tiktok")
async def cb_admin_tiktok(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    pending = await get_pending_tiktok_submissions()
    if not pending:
        await callback.message.edit_text(
            "🎬 *TikTok Queue*\n\nNo pending submissions.",
            reply_markup=kb_back(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"🎬 *TikTok Queue* — {len(pending)} pending\n\nSending submissions now…",
        reply_markup=kb_back(),
    )
    await callback.answer()

    for sub in pending[:10]:
        tier_label = "below minimum"
        from config import TIKTOK_TIERS
        for threshold, days, label in TIKTOK_TIERS:
            if sub["views_claimed"] >= threshold:
                tier_label = f"{label} ({days}d)"
                break

        await callback.message.answer(
            f"🎬 *Submission #{sub['id']}*\n\n"
            f"User: @{sub['username']} (`{sub['user_id']}`)\n"
            f"Views claimed: *{sub['views_claimed']:,}*\n"
            f"Claimed tier: *{tier_label}*\n"
            f"Submitted: {sub['submitted_at'][:16]}\n"
            f"🔗 {sub['tiktok_url']}",
            reply_markup=kb_tiktok_action(sub["id"], sub["user_id"]),
        )


@router.callback_query(F.data.startswith("tt_approve_"))
async def cb_tt_approve(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    # Callback format: tt_approve_{sub_id}_{user_id}_{days}
    parts      = callback.data.split("_")
    sub_id     = int(parts[2])
    target_uid = int(parts[3])
    days       = int(parts[4])

    # Generate key and store against submission
    key = await create_promo_key(days, label=f"TikTok #{sub_id}")
    await resolve_tiktok_submission(sub_id, "approved", days_granted=days, promo_key=key)

    if days >= 30:
        label = "1 Month"
    elif days == 25:
        label = "25 Days"
    elif days == 14:
        label = "14 Days"
    elif days == 3:
        label = "3 Days"
    else:
        label = "1 Day"

    await callback.message.edit_text(
        f"✅ Submission #{sub_id} approved — {label}\nKey: `{key}`"
    )
    await callback.answer(f"Approved: {label}")

    # Send key to user
    try:
        await callback.bot.send_message(
            target_uid,
            f"🎉 *TikTok Video Approved\\!*\n\n"
            f"Your video was reviewed and verified\\. Here's your reward key:\n\n"
            f"`{key}`\n\n"
            f"🏆 Duration: *{label}*\n\n"
            f"Tap *🔑 Redeem Key* in the main menu and enter this code to activate your Premium\\.",
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("tt_reject_"))
async def cb_tt_reject(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    parts      = callback.data.split("_")
    sub_id     = int(parts[2])
    target_uid = int(parts[3])

    await resolve_tiktok_submission(sub_id, "rejected")
    await callback.message.edit_text(f"❌ Submission #{sub_id} rejected.")
    await callback.answer("Rejected.")

    try:
        await callback.bot.send_message(
            target_uid,
            "❌ *TikTok Submission Not Approved*\n\n"
            "Your video didn't meet the requirements for this campaign\\.\n"
            "Make sure your video:\n"
            "• Is about BotFactory / AI bot building\n"
            f"• Tags or mentions the bot in bio, caption, or comments\n\n"
            "You can submit a new video anytime\\. Questions? DM @krutoichel224",
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("tt_ban_"))
async def cb_tt_ban(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id, callback.from_user.username or ""):
        await callback.answer("Not authorised.", show_alert=True)
        return

    parts      = callback.data.split("_")
    sub_id     = int(parts[2])
    target_uid = int(parts[3])

    await resolve_tiktok_submission(sub_id, "rejected")
    await set_media_ban(target_uid, True)
    await callback.message.edit_text(
        f"🚫 Submission #{sub_id} rejected — user `{target_uid}` media-banned."
    )
    await callback.answer("Rejected + banned.")

    try:
        await callback.bot.send_message(
            target_uid,
            "🚫 *Media Privilege Revoked*\n\n"
            "Your TikTok submission has been rejected and your media access has been "
            "permanently revoked due to a violation of the campaign rules\\.\n\n"
            "Contact @krutoichel224 if you believe this is an error\\.",
        )
    except Exception:
        pass
