# handlers/create.py — bot creation FSM + template browser
import asyncio
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command

from database import (
    get_daily_usage, is_premium as check_premium,
    add_usage, save_bot, get_user_bots,
)
from keyboards import kb_main_menu, kb_back, kb_confirm_create, kb_templates
from generator import generate_bot, TEMPLATES
from config import FREE_DAILY_SECONDS, FREE_DAILY_BOTS

router = Router()


class CreateState(StatesGroup):
    describe  = State()
    confirm   = State()


# ─── Entry points ─────────────────────────────────────────────────────────────

@router.callback_query(F.data == "create_bot")
async def cb_create_bot(callback: CallbackQuery, state: FSMContext):
    uid = callback.from_user.id
    premium = await check_premium(uid)

    if not premium:
        secs, bots = await get_daily_usage(uid)
        if secs >= FREE_DAILY_SECONDS or bots >= FREE_DAILY_BOTS:
            await callback.message.edit_text(
                "⏰ *Daily limit reached*\n\n"
                "You've used your free quota for today.\n"
                "Reset happens at midnight UTC.\n\n"
                "⚡ Upgrade to Premium for *unlimited* generation!",
                reply_markup=kb_back(),
            )
            await callback.answer()
            return

    await state.set_state(CreateState.describe)
    await callback.message.edit_text(
        "🛠 *Create Your Bot*\n\n"
        "Describe what you want your bot to do.\n"
        "Be specific — the AI builds exactly what you describe.\n\n"
        "━━━━━━━━━━━━━━━━\n"
        "💡 *Good example:*\n"
        "_A bot for my Etsy shop. Users type /track [order_id] and get a status update. "
        "Admin types /update [order_id] [status] to set the status. "
        "Data stored in SQLite. Clean inline keyboard navigation._\n\n"
        "Type your description below (or /cancel to go back):",
    )
    await callback.answer()


@router.callback_query(F.data == "templates")
async def cb_templates(callback: CallbackQuery):
    await callback.message.edit_text(
        "📋 *Bot Templates*\n\n"
        "Pick a template — it pre-fills a detailed description "
        "you can then generate directly or customise first.",
        reply_markup=kb_templates(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("tpl_"))
async def cb_use_template(callback: CallbackQuery, state: FSMContext):
    desc = TEMPLATES.get(callback.data)
    if not desc:
        await callback.answer("Template not found!", show_alert=True)
        return

    await state.update_data(description=desc)
    await state.set_state(CreateState.confirm)

    preview = desc[:350] + ("…" if len(desc) > 350 else "")
    await callback.message.edit_text(
        f"📋 *Template Loaded*\n\n```\n{preview}\n```\n\n"
        "Generate this bot, or edit the description first?",
        reply_markup=kb_confirm_create(),
    )
    await callback.answer()


# ─── Description input ────────────────────────────────────────────────────────

@router.message(CreateState.describe)
async def handle_description(message: Message, state: FSMContext):
    text = (message.text or "").strip()

    if text.startswith("/"):
        await state.clear()
        await message.answer("Cancelled.", reply_markup=kb_main_menu())
        return

    if len(text) < 15:
        await message.answer(
            "📝 Too short — give me at least 15 characters.\n"
            "More detail = better bot!"
        )
        return

    await state.update_data(description=text)
    await state.set_state(CreateState.confirm)

    preview = text[:350] + ("…" if len(text) > 350 else "")
    await message.answer(
        f"🔍 *Review Your Request*\n\n```\n{preview}\n```\n\n"
        "Ready to generate?",
        reply_markup=kb_confirm_create(),
    )


@router.callback_query(F.data == "edit_description", CreateState.confirm)
async def cb_edit(callback: CallbackQuery, state: FSMContext):
    await state.set_state(CreateState.describe)
    await callback.message.edit_text(
        "✏️ *Edit Description*\n\nType your updated bot description:"
    )
    await callback.answer()


@router.callback_query(F.data == "cancel_create")
async def cb_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "Cancelled. What would you like to do?",
        reply_markup=kb_main_menu(),
    )
    await callback.answer()


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Cancelled.", reply_markup=kb_main_menu())


# ─── Generation ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "confirm_generate", CreateState.confirm)
async def cb_generate(callback: CallbackQuery, state: FSMContext):
    uid = callback.from_user.id
    premium = await check_premium(uid)
    data = await state.get_data()
    description = data.get("description", "")
    await state.clear()

    # Re-check quota
    if not premium:
        secs, bots = await get_daily_usage(uid)
        if secs >= FREE_DAILY_SECONDS or bots >= FREE_DAILY_BOTS:
            await callback.message.edit_text(
                "⏰ Daily limit hit! Try again tomorrow or upgrade to Premium.",
                reply_markup=kb_back(),
            )
            await callback.answer()
            return

    spinner = await callback.message.edit_text(
        "⚙️ *Generating your bot…*\n\n"
        "🔄 AI is writing the code…\n"
        "_This takes 30–90 seconds. Sit tight._"
    )
    await callback.answer("Generating — please wait!")

    try:
        result = await generate_bot(description, premium=premium)
    except Exception as exc:
        await spinner.edit_text(
            f"❌ *Generation failed*\n\n`{str(exc)[:300]}`\n\n"
            "Please try again or contact @krutoichel224",
            reply_markup=kb_back(),
        )
        return

    # Track usage
    await add_usage(uid, result["elapsed"])
    await save_bot(uid, result["bot_name"], description[:200])

    # Build caption
    setup_preview = result["setup"][:600]
    caption = (
        f"✅ *{result['bot_name']}* — Generated!\n\n"
        f"⏱ Time: {result['elapsed']}s\n\n"
        f"📦 *Quick Setup:*\n{setup_preview}\n\n"
        f"👇 Download `main.py` and `requirements.txt` below"
    )

    # Deliver files
    await spinner.delete()

    code_file = BufferedInputFile(result["code"].encode(), filename="main.py")
    await callback.message.answer_document(code_file, caption=caption[:1024])

    if result["requirements"]:
        req_file = BufferedInputFile(
            result["requirements"].encode(), filename="requirements.txt"
        )
        await callback.message.answer_document(
            req_file,
            caption="📋 Install with: `pip install -r requirements.txt`",
        )

    await callback.message.answer(
        "🎉 Your bot code is ready!\n\n"
        "Need something tweaked or want to build another?",
        reply_markup=kb_main_menu(),
    )


# ─── Bot history ──────────────────────────────────────────────────────────────

@router.callback_query(F.data == "my_bots")
async def cb_my_bots(callback: CallbackQuery):
    uid = callback.from_user.id
    bots = await get_user_bots(uid)

    if not bots:
        text = (
            "🤖 *Your Bots*\n\n"
            "No bots yet — tap *Create Bot* to build your first one!"
        )
    else:
        text = f"🤖 *Your Bots* ({len(bots)} total)\n\n"
        for i, bot in enumerate(bots[:10], 1):
            day = bot["created_at"][:10]
            desc = bot["description"][:70]
            if len(bot["description"]) > 70:
                desc += "…"
            text += f"*{i}.* {bot['bot_name']} — `{day}`\n_{desc}_\n\n"

    await callback.message.edit_text(text, reply_markup=kb_back())
    await callback.answer()
