"""Telegram bot: hisobni ulash va bildirishnomalarni qabul qilish.

Ishga tushirish: `make bot` yoki `uv run python -m app.bot`

Ulash jarayoni:
1. Foydalanuvchi portalda Profil → Telegram → «Ulash» ni bosadi.
2. Portal bir martalik havola beradi: https://t.me/<bot>?start=<kod>
3. Bot /start <kod> ni oladi va chat'ni hisobga bog'laydi.

Arizalar: «Tasdiqlash kerak» xabarida tugmalar bor. «Tasdiqlash» darhol bajariladi,
«Rad etish» bosilganda bot sababini so'raydi va keyingi xabarni izoh sifatida oladi.
"""

import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BotCommand, CallbackQuery, Message
from sqlalchemy import select

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.core.i18n import normalize_lang, t
from app.core.modules import Module
from app.modules.access.service import load_permissions
from app.modules.attendance import service as attendance
from app.modules.attendance.calendar import WorkCalendar, load_rules
from app.modules.attendance.models import AttendanceSource
from app.modules.audit import service as audit
from app.modules.notifications import service as notifications
from app.modules.organization.toggles import ensure_enabled
from app.modules.requests import service as requests
from app.modules.users.models import User

logger = logging.getLogger("korxon.bot")
router = Router()


def _lang(message: Message, user: User | None = None) -> str:
    if user:
        return user.language
    return normalize_lang(message.from_user.language_code if message.from_user else None)


@router.message(CommandStart(deep_link=True))
async def start_with_code(message: Message, command: CommandObject) -> None:
    """/start <kod> — hisobni ulash."""
    chat_id = message.chat.id
    username = message.from_user.username if message.from_user else None
    async with SessionLocal() as session:
        user = await notifications.link_chat(session, command.args or "", chat_id, username)
        if user is None:
            await message.answer(t("bot.invalid_code", _lang(message)))
            return
        await notifications.notify(session, [user], "telegram_linked", link="/profile")
        await session.commit()
        await message.answer(t("bot.linked", user.language, name=user.full_name))


@router.message(CommandStart())
async def start(message: Message) -> None:
    """/start — salomlashish va yo'riqnoma."""
    await message.answer(t("bot.welcome", _lang(message), app=settings.app_name))


@router.message(Command("me"))
async def me(message: Message) -> None:
    """/me — qaysi hisob ulanganini ko'rsatadi."""
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.telegram_chat_id == message.chat.id))
    if user is None:
        await message.answer(t("bot.not_linked", _lang(message)))
        return
    await message.answer(t("bot.me", user.language, name=user.full_name, role=user.role))


@router.message(Command("stop"))
async def stop(message: Message) -> None:
    """/stop — Telegram'ni hisobdan uzish."""
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.telegram_chat_id == message.chat.id))
        if user is None:
            await message.answer(t("bot.not_linked", _lang(message)))
            return
        notifications.unlink(user)
        await session.commit()
        await message.answer(t("bot.unlinked", user.language))


async def _attendance(message: Message, arrive: bool) -> None:
    """/in va /out — ishga kelish va ketishni belgilash."""
    async with SessionLocal() as session:
        user = await _linked_user(session, message.chat.id)
        if user is None:
            await message.answer(t("bot.not_linked", _lang(message)))
            return
        lang = user.language
        audit.start(None, "Telegram bot")
        audit.set_actor(user.id, user.full_name)
        try:
            await ensure_enabled(session, Module.ATTENDANCE)
            if arrive:
                record = await attendance.check_in(session, user, AttendanceSource.TELEGRAM)
            else:
                record = await attendance.check_out(session, user, AttendanceSource.TELEGRAM)
            rules = await load_rules(session)
            cal = await WorkCalendar.load(session, record.date, record.date, rules)
            late = attendance.late_minutes(rules, cal, record)
            hours = attendance.hours(record)
            await session.commit()
        except AppError as exc:
            error = t(exc.code, lang, **exc.params)
            await message.answer(t("bot.action_failed", lang, error=error))
            return
    at = (record.check_in_at if arrive else record.check_out_at) or record.check_in_at
    time = at.astimezone(rules.tz).strftime("%H:%M") if at else ""
    if arrive:
        code = "bot.checked_in_late" if late else "bot.checked_in"
        await message.answer(t(code, lang, time=time, minutes=late))
    else:
        await message.answer(t("bot.checked_out", lang, time=time, hours=hours or 0))


@router.message(Command("in"))
async def arrive(message: Message) -> None:
    await _attendance(message, arrive=True)


@router.message(Command("out"))
async def leave(message: Message) -> None:
    await _attendance(message, arrive=False)


class RejectFlow(StatesGroup):
    """«Rad etish» bosilgandan keyin sababini kutish."""

    reason = State()


async def _linked_user(session, chat_id: int) -> User | None:
    user = await session.scalar(select(User).where(User.telegram_chat_id == chat_id))
    if user is None or not user.is_active:
        return None
    return await load_permissions(session, user)


async def _decide(
    bot: Bot, chat_id: int, request_id: int, approve: bool, comment: str | None
) -> str:
    """Qarorni bajaradi va natija matnini qaytaradi (foydalanuvchi tilida)."""
    async with SessionLocal() as session:
        user = await _linked_user(session, chat_id)
        if user is None:
            return t("bot.not_linked")
        lang = user.language
        # Botdagi qaror ham audit jurnaliga tushsin (kim — Telegram orqali)
        audit.start(None, "Telegram bot")
        audit.set_actor(user.id, user.full_name)
        try:
            await ensure_enabled(session, Module.REQUESTS)
            _, sent = await requests.decide(session, user, request_id, approve, comment)
            await session.commit()
        except AppError as exc:
            return t("bot.action_failed", lang, error=t(exc.code, lang, **exc.params))
    await notifications.deliver([n.id for n in sent])
    return t("bot.approved" if approve else "bot.rejected", lang)


@router.callback_query(F.data.startswith("req:"))
async def request_decision(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    """Ariza xabaridagi «Tasdiqlash» / «Rad etish» tugmalari."""
    _, action, ref = (callback.data or "").split(":", 2)
    message = callback.message
    chat_id = message.chat.id if message else callback.from_user.id
    if not ref.isdigit():
        await callback.answer()
        return
    if action == "reject":
        async with SessionLocal() as session:
            user = await _linked_user(session, chat_id)
        lang = user.language if user else normalize_lang(callback.from_user.language_code)
        await state.set_state(RejectFlow.reason)
        await state.update_data(
            request_id=int(ref), message_id=message.message_id if message else None
        )
        await bot.send_message(chat_id, t("bot.reject_reason", lang))
        await callback.answer()
        return
    result = await _decide(bot, chat_id, int(ref), True, None)
    await callback.answer(result, show_alert=not result.startswith("✅"))
    if message and result.startswith("✅"):
        await bot.edit_message_reply_markup(
            chat_id=chat_id, message_id=message.message_id, reply_markup=None
        )
        await bot.send_message(chat_id, result, reply_to_message_id=message.message_id)


@router.message(RejectFlow.reason)
async def reject_reason(message: Message, state: FSMContext, bot: Bot) -> None:
    """«Rad etish» dan keyingi xabar — sababi. /cancel — bekor qilish."""
    data = await state.get_data()
    await state.clear()
    comment = (message.text or "").strip()
    if not comment or comment.startswith("/"):
        await message.answer(t("bot.cancelled", _lang(message)))
        return
    result = await _decide(bot, message.chat.id, data["request_id"], False, comment[:2000])
    await message.answer(result)
    if data.get("message_id") and result.startswith("❌ "):
        await bot.edit_message_reply_markup(
            chat_id=message.chat.id, message_id=data["message_id"], reply_markup=None
        )


async def main() -> None:
    """Botni long-polling rejimida ishga tushiradi."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    if not settings.telegram_enabled:
        logger.warning(
            "TELEGRAM_BOT_TOKEN berilmagan — bot ishga tushmadi. .env faylini tekshiring."
        )
        return
    bot = Bot(settings.telegram_bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Boshlash / Начать"),
            BotCommand(command="in", description="Ishga keldim / Пришёл на работу"),
            BotCommand(command="out", description="Ishdan ketdim / Ушёл с работы"),
            BotCommand(command="me", description="Ulangan hisob / Подключённый аккаунт"),
            BotCommand(command="stop", description="Uzish / Отключить"),
            BotCommand(command="cancel", description="Bekor qilish / Отмена"),
        ]
    )
    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    me_info = await bot.get_me()
    logger.info("Bot ishga tushdi: @%s", me_info.username)
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
