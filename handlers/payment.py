# handlers/payment.py — Telegram Stars invoices + gift card flow
from aiogram import Router, F
from aiogram.types import (
    Message, CallbackQuery,
    LabeledPrice, PreCheckoutQuery,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import grant_premium, save_gift_request, log_payment
from keyboards import kb_premium, kb_giftcard_plan, kb_back, kb_main_menu, kb_gift_action
from config import ADMIN_ID, PREMIUM_STARS_MONTHLY, PREMIUM_STARS_3MONTH

router = Router()

PREMIUM_TEXT = """\
⚡ *BotFactory Premium*

✅ Unlimited daily bot generation
✅ Larger, more complex bots (4,500 tokens vs 2,500)
✅ Priority AI processing
✅ All 8 premium templates
✅ Database-backed bots
✅ Payment-integrated bots
✅ Priority support from @krutoichel224

━━━━━━━━━━━━━━━━
Choose a plan below 👇
"""

PLAN_MONTHS = {
    "pay_stars_1m": (1, PREMIUM_STARS_MONTHLY, "1 Month"),
    "pay_stars_3m": (3, PREMIUM_STARS_3MONTH, "3 Months"),
}


class GiftState(StatesGroup):
    choose_plan = State()
    enter_code  = State()


# ─── Premium page ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "go_premium")
async def cb_go_premium(callback: CallbackQuery):
    await callback.message.edit_text(PREMIUM_TEXT, reply_markup=kb_premium())
    await callback.answer()


# ─── Telegram Stars ───────────────────────────────────────────────────────────

@router.callback_query(F.data.in_({"pay_stars_1m", "pay_stars_3m"}))
async def cb_pay_stars(callback: CallbackQuery):
    plan_key = callback.data
    months, stars, label = PLAN_MONTHS[plan_key]

    await callback.answer()
    await callback.bot.send_invoice(
        chat_id=callback.from_user.id,
        title=f"⚡ BotFactory Premium — {label}",
        description=(
            "Unlimited bot generation, advanced AI, priority processing. "
            f"Access valid for {30 * months} days."
        ),
        payload=f"premium_{months}m_{callback.from_user.id}",
        currency="XTR",          # Telegram Stars
        prices=[LabeledPrice(label=f"Premium {label}", amount=stars)],
        provider_token="",        # Empty string required for Stars
    )


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    # Always confirm — Telegram requires a response within 10 s
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def on_payment_success(message: Message):
    payment = message.successful_payment
    payload = payment.invoice_payload  # e.g. "premium_1m_123456"

    months = 1
    if payload.startswith("premium_"):
        try:
            months = int(payload.split("_")[1].replace("m", ""))
        except (IndexError, ValueError):
            months = 1

    uid = message.from_user.id
    await grant_premium(uid, months)
    await log_payment(
        uid,
        method="stars",
        stars=payment.total_amount,
        plan=f"{months}m",
        charge_id=payment.telegram_payment_charge_id,
    )

    await message.answer(
        f"🎉 *Payment received — Premium activated!*\n\n"
        f"⚡ You now have *{months * 30} days* of unlimited access.\n\n"
        "Go build something great!",
        reply_markup=kb_main_menu(),
    )

    # Notify admin
    if ADMIN_ID:
        try:
            uname = message.from_user.username or str(uid)
            await message.bot.send_message(
                ADMIN_ID,
                f"💰 *Stars Payment*\n\n"
                f"User: @{uname} (`{uid}`)\n"
                f"Stars: {payment.total_amount}\n"
                f"Plan: {months}m\n"
                f"Charge ID: `{payment.telegram_payment_charge_id}`",
            )
        except Exception:
            pass


# ─── Gift card flow ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "pay_giftcard")
async def cb_pay_giftcard(callback: CallbackQuery, state: FSMContext):
    await state.set_state(GiftState.choose_plan)
    await callback.message.edit_text(
        "🎁 *Gift Card Payment*\n\n"
        "Pay with a *Google Play* or *App Store* gift card.\n\n"
        "How long would you like Premium for?",
        reply_markup=kb_giftcard_plan(),
    )
    await callback.answer()


@router.callback_query(F.data.in_({"gc_plan_1m", "gc_plan_3m"}), GiftState.choose_plan)
async def cb_gc_plan(callback: CallbackQuery, state: FSMContext):
    months = 1 if callback.data == "gc_plan_1m" else 3
    await state.update_data(months=months)
    await state.set_state(GiftState.enter_code)

    await callback.message.edit_text(
        f"🎁 *Gift Card — {months} Month{'s' if months > 1 else ''}*\n\n"
        "Steps:\n"
        f"1. Send a gift card worth enough to @krutoichel224\n"
        "2. Paste your gift card code below\n"
        "3. We verify and activate within a few hours\n\n"
        "━━━━━━━━━━━━━━━━\n"
        "Enter your gift card code now\n"
        "_(or /cancel to go back)_:",
        reply_markup=None,
    )
    await callback.answer()


@router.message(GiftState.enter_code)
async def handle_gc_code(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if text.startswith("/"):
        await state.clear()
        await message.answer("Cancelled.", reply_markup=kb_main_menu())
        return

    if len(text) < 4:
        await message.answer("That doesn't look like a valid code. Try again:")
        return

    data = await state.get_data()
    months = data.get("months", 1)
    user = message.from_user
    await state.clear()

    request_id = await save_gift_request(
        user.id, user.username or "", text, f"{months}m"
    )
    await log_payment(user.id, method="giftcard", stars=0, plan=f"{months}m")

    masked = text[:4] + "*" * max(0, len(text) - 4)
    await message.answer(
        f"✅ *Gift Card Submitted*\n\n"
        f"Code: `{masked}`\n"
        f"Plan: {months} month{'s' if months > 1 else ''}\n\n"
        "We'll verify and activate your Premium within a few hours.\n"
        "You'll get a notification here when it's done.\n\n"
        "Questions? DM @krutoichel224",
        reply_markup=kb_main_menu(),
    )

    # Notify admin
    if ADMIN_ID:
        try:
            uname = user.username or str(user.id)
            await message.bot.send_message(
                ADMIN_ID,
                f"🎁 *New Gift Card Request #{request_id}*\n\n"
                f"User: @{uname} (`{user.id}`)\n"
                f"Name: {user.full_name}\n"
                f"Code: `{text}`\n"
                f"Plan: {months}m",
                reply_markup=kb_gift_action(request_id, user.id),
            )
        except Exception:
            pass
