# keyboards.py — every InlineKeyboard definition
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def kb_main_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="🛠 Create Bot",   callback_data="create_bot"),
        InlineKeyboardButton(text="📋 Templates",    callback_data="templates"),
    )
    b.row(
        InlineKeyboardButton(text="📊 My Status",    callback_data="my_status"),
        InlineKeyboardButton(text="⚡ Go Premium",   callback_data="go_premium"),
    )
    b.row(
        InlineKeyboardButton(text="🤖 My Bots",      callback_data="my_bots"),
        InlineKeyboardButton(text="❓ Help",          callback_data="help"),
    )
    b.row(
        InlineKeyboardButton(text="🎬 Free via TikTok", callback_data="tiktok_promo"),
        InlineKeyboardButton(text="🔑 Redeem Key",       callback_data="redeem_key"),
    )
    return b.as_markup()


def kb_back() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🏠 Main Menu", callback_data="main_menu")
    ]])


def kb_confirm_create() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="🚀 Generate",   callback_data="confirm_generate"),
        InlineKeyboardButton(text="✏️ Edit",        callback_data="edit_description"),
    )
    b.row(InlineKeyboardButton(text="❌ Cancel", callback_data="cancel_create"))
    return b.as_markup()


def kb_templates() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    templates = [
        ("📢 Announcement Bot",   "tpl_announce"),
        ("❓ FAQ Bot",             "tpl_faq"),
        ("👋 Group Welcome Bot",  "tpl_welcome"),
        ("📊 Poll & Quiz Bot",    "tpl_poll"),
        ("⏰ Reminder Bot",       "tpl_reminder"),
        ("🛒 Mini Store Bot",     "tpl_store"),
        ("🎟 Ticket Support Bot", "tpl_support"),
        ("📈 Crypto Price Bot",   "tpl_crypto"),
    ]
    for name, cb in templates:
        b.row(InlineKeyboardButton(text=name, callback_data=cb))
    b.row(InlineKeyboardButton(text="🏠 Back", callback_data="main_menu"))
    return b.as_markup()


def kb_premium() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(
        text="⭐ 1 Month — 500 Stars",
        callback_data="pay_stars_1m"
    ))
    b.row(InlineKeyboardButton(
        text="⭐ 3 Months — 1200 Stars  (save 20%)",
        callback_data="pay_stars_3m"
    ))
    b.row(InlineKeyboardButton(
        text="💳 Pay with Crypto (USDT)",
        callback_data="pay_crypto"
    ))
    b.row(InlineKeyboardButton(
        text="🎁 Pay with Gift Card",
        callback_data="pay_giftcard"
    ))
    b.row(InlineKeyboardButton(text="🏠 Back", callback_data="main_menu"))
    return b.as_markup()


def kb_giftcard_plan() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="1 Month",  callback_data="gc_plan_1m"),
        InlineKeyboardButton(text="3 Months", callback_data="gc_plan_3m"),
    )
    b.row(InlineKeyboardButton(text="🔙 Back", callback_data="go_premium"))
    return b.as_markup()


def kb_tiktok_promo() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="📤 Submit My Video", callback_data="tiktok_submit"))
    b.row(InlineKeyboardButton(text="🔑 Redeem a Key",   callback_data="redeem_key"))
    b.row(InlineKeyboardButton(text="🏠 Back",           callback_data="main_menu"))
    return b.as_markup()


def kb_tiktok_cancel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="❌ Cancel", callback_data="tiktok_promo")
    ]])


def kb_admin() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="👥 Users",         callback_data="admin_users"),
        InlineKeyboardButton(text="📊 Stats",         callback_data="admin_stats"),
    )
    b.row(
        InlineKeyboardButton(text="🎁 Gift Requests", callback_data="admin_gifts"),
        InlineKeyboardButton(text="📢 Broadcast",     callback_data="admin_broadcast"),
    )
    b.row(
        InlineKeyboardButton(text="🎬 TikTok Queue",  callback_data="admin_tiktok"),
    )
    return b.as_markup()


def kb_gift_action(request_id: int, user_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(
            text="✅ Approve",
            callback_data=f"gc_approve_{request_id}_{user_id}"
        ),
        InlineKeyboardButton(
            text="❌ Reject",
            callback_data=f"gc_reject_{request_id}_{user_id}"
        ),
    )
    return b.as_markup()


def kb_tiktok_action(sub_id: int, user_id: int) -> InlineKeyboardMarkup:
    """Admin keyboard for reviewing a TikTok submission — approve with tier or reject."""
    b = InlineKeyboardBuilder()
    # Approve buttons — each grants the right number of days and generates a key
    b.row(
        InlineKeyboardButton(text="✅ 1 Day",  callback_data=f"tt_approve_{sub_id}_{user_id}_1"),
        InlineKeyboardButton(text="✅ 3 Days", callback_data=f"tt_approve_{sub_id}_{user_id}_3"),
        InlineKeyboardButton(text="✅ 14d",    callback_data=f"tt_approve_{sub_id}_{user_id}_14"),
    )
    b.row(
        InlineKeyboardButton(text="✅ 25 Days",   callback_data=f"tt_approve_{sub_id}_{user_id}_25"),
        InlineKeyboardButton(text="✅ 1 Month",   callback_data=f"tt_approve_{sub_id}_{user_id}_30"),
    )
    b.row(
        InlineKeyboardButton(text="❌ Reject",         callback_data=f"tt_reject_{sub_id}_{user_id}"),
        InlineKeyboardButton(text="🚫 Reject + Ban",   callback_data=f"tt_ban_{sub_id}_{user_id}"),
    )
    return b.as_markup()
