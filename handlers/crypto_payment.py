# handlers/crypto_payment.py — USDT payments via CryptoPay (@CryptoBot)
# Language: Python 3.11+ | File: handlers/crypto_payment.py | Target: aiogram 3.x
import httpx
from aiogram import Router, F
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import CRYPTOPAY_API_KEY, CRYPTO_PLANS
from database import grant_premium_days, grant_lifetime_premium

router = Router()

CRYPTOPAY_BASE = "https://pay.crypt.bot/api"


# ─── CryptoPay API helpers ────────────────────────────────────────────────────

async def _create_invoice(amount: float, description: str, payload: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{CRYPTOPAY_BASE}/createInvoice",
            headers={"Crypto-Pay-API-Token": CRYPTOPAY_API_KEY},
            json={
                "asset":       "USDT",
                "amount":      f"{amount:.2f}",
                "description": description,
                "payload":     payload,
                "expires_in":  3600,  # 1 hour window
            },
        )
        data = resp.json()
    if data.get("ok"):
        return data["result"]
    raise ValueError(str(data.get("error", {}).get("name", "unknown error")))


async def _get_invoice_status(invoice_id: int) -> str:
    """Returns 'paid', 'active', 'expired', or 'unknown'."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{CRYPTOPAY_BASE}/getInvoices",
            headers={"Crypto-Pay-API-Token": CRYPTOPAY_API_KEY},
            params={"invoice_ids": str(invoice_id)},
        )
        data = resp.json()
    if data.get("ok"):
        items = data["result"].get("items", [])
        if items:
            return items[0]["status"]
    return "unknown"


# ─── Keyboards ────────────────────────────────────────────────────────────────

def kb_crypto_plans() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(text="⏳ 2 Weeks  —  $5 USDT",   callback_data="cpay_2weeks"))
    b.row(InlineKeyboardButton(text="📅 1 Month  —  $10 USDT",  callback_data="cpay_1month"))
    b.row(InlineKeyboardButton(text="♾️ Lifetime  —  $30 USDT", callback_data="cpay_lifetime"))
    b.row(InlineKeyboardButton(text="🔙 Back",                   callback_data="go_premium"))
    return b.as_markup()


def kb_check_payment(invoice_id: int, plan_key: str) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.row(InlineKeyboardButton(
        text="✅ I've Paid — Check Now",
        callback_data=f"cpay_check_{invoice_id}_{plan_key}",
    ))
    b.row(InlineKeyboardButton(text="❌ Cancel", callback_data="go_premium"))
    return b.as_markup()


# ─── Handlers ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "pay_crypto")
async def cb_pay_crypto(callback: CallbackQuery):
    await callback.message.edit_text(
        "💳 *Pay with Crypto*\n\n"
        "We accept *USDT* — a stablecoin always worth exactly $1\\.\n"
        "Payments are instant and processed by @CryptoBot\\.\n\n"
        "Choose your plan:",
        reply_markup=kb_crypto_plans(),
    )
    await callback.answer()


@router.callback_query(F.data.in_({"cpay_2weeks", "cpay_1month", "cpay_lifetime"}))
async def cb_cpay_plan(callback: CallbackQuery):
    plan_key = callback.data.replace("cpay_", "")
    plan     = CRYPTO_PLANS.get(plan_key)
    if not plan:
        await callback.answer("Unknown plan.", show_alert=True)
        return

    await callback.answer()
    await callback.message.edit_text("⏳ Creating your invoice…")

    uid = callback.from_user.id
    try:
        invoice = await _create_invoice(
            amount=plan["usd"],
            description=f"BotFactory Premium — {plan['label']}",
            payload=f"{uid}:{plan_key}",
        )
    except Exception as e:
        await callback.message.edit_text(
            "❌ *Couldn't create invoice*\n\n"
            "Try again in a moment or contact @krutoichel224\\.\n"
            f"`{e}`"
        )
        return

    invoice_id = invoice["invoice_id"]
    pay_url    = invoice["pay_url"]
    usd        = plan["usd"]
    label      = plan["label"]

    await callback.message.edit_text(
        f"💳 *{label} — ${usd:.0f} USDT*\n\n"
        f"1\\. Tap the payment link below\n"
        f"2\\. Send exactly *${usd:.0f} USDT* on the page that opens\n"
        f"3\\. Come back here and tap *I've Paid*\n\n"
        f"[🔗 Open Payment Page]({pay_url})\n\n"
        f"⏱ Invoice valid for 1 hour\\.",
        reply_markup=kb_check_payment(invoice_id, plan_key),
    )


@router.callback_query(F.data.startswith("cpay_check_"))
async def cb_cpay_check(callback: CallbackQuery):
    # Format: cpay_check_{invoice_id}_{plan_key}
    # plan_key is the last segment; invoice_id is second to last
    parts      = callback.data.split("_")
    plan_key   = parts[-1]            # 2weeks / 1month / lifetime
    invoice_id = int(parts[-2])       # numeric invoice id
    plan       = CRYPTO_PLANS.get(plan_key)
    uid        = callback.from_user.id

    await callback.answer("Checking…")

    try:
        status = await _get_invoice_status(invoice_id)
    except Exception:
        await callback.answer(
            "Couldn't reach payment server. Try again.", show_alert=True
        )
        return

    if status == "paid":
        if plan_key == "lifetime":
            await grant_lifetime_premium(uid)
            label = "♾️ Lifetime"
        else:
            await grant_premium_days(uid, plan["days"])
            label = plan["label"]

        await callback.message.edit_text(
            f"🎉 *Payment Confirmed\\!*\n\n"
            f"⚡ *{label}* Premium is now active\\.\n"
            f"Go build something great\\!"
        )

    elif status == "expired":
        await callback.message.edit_text(
            "⌛ *Invoice Expired*\n\n"
            "The 1\\-hour window closed\\. "
            "Go back to the Premium menu and start a new payment\\."
        )

    else:
        # Still active / unpaid
        await callback.message.edit_text(
            "⏳ *Payment Not Detected Yet*\n\n"
            "Make sure you completed the payment on the CryptoPay page\\.\n"
            "It usually confirms within seconds — tap the button again once you've sent\\.",
            reply_markup=kb_check_payment(invoice_id, plan_key),
        )
