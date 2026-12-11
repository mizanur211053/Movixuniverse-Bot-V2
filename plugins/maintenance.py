import logging
from pyrogram import Client, filters, enums, StopPropagation
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from pyrogram.errors import MessageNotModified
from info import ADMINS, SUPPORT_CHAT_ID
from database.users_chats_db import db
from Script import script
from utils import temp

logger = logging.getLogger(__name__)

import time as _time
_status_cache = {"value": False, "at": 0.0}
_notice_at = {}

async def _is_maintenance(client):
    now = _time.monotonic()
    if now - _status_cache["at"] < 30:
        return _status_cache["value"]
    bot_id = temp.ME or getattr(client.me, "id", None)
    value = bool(bot_id and await db.maintenance_status(bot_id))
    _status_cache.update(value=value, at=now)
    return value


def build_maintenance_panel(bot_mention: str, is_maintenance: bool):
    """Generate aesthetic UI text and inline keyboard for Maintenance Mode panel."""
    status_badge = "🟢 <b>চালু (সক্রিয়)</b>" if is_maintenance else "🔴 <b>বন্ধ (নিষ্ক্রিয়)</b>"
    
    text = (
        "<b>╭────────[ 🛠️ রক্ষণাবেক্ষণ প্যানেল ]────────⍟</b>\n"
        f"<b>├⍟ বট :</b> {bot_mention}\n"
        f"<b>├⍟ অবস্থা :</b> {status_badge}\n"
        "<b>╰─────────────────────────────────────⍟</b>\n\n"
        "<blockquote>⚙️ <i>রক্ষণাবেক্ষণ মোড <b>চালু</b> থাকলে, সাধারণ ব্যবহারকারীরা একটি আপডেট নোটিশ দেখে ব্লক হয়ে যাবেন। অ্যাডমিনরা তখনও সব ফিচার ব্যবহার করতে পারবেন।</i></blockquote>\n\n"
        "<b>👇 টগল করতে নিচের বোতামগুলো ব্যবহার করুন :</b>"
    )

    toggle_btn = (
        InlineKeyboardButton("🔴 রক্ষণাবেক্ষণ বন্ধ করুন", callback_data="maintenance_off")
        if is_maintenance
        else InlineKeyboardButton("🟢 রক্ষণাবেক্ষণ চালু করুন", callback_data="maintenance_on")
    )

    buttons = [
        [toggle_btn],
        [
            InlineKeyboardButton("🔄 রিফ্রেশ", callback_data="maintenance_refresh"),
            InlineKeyboardButton("🚫 বন্ধ করুন", callback_data="close_data")
        ]
    ]
    return text, InlineKeyboardMarkup(buttons)


@Client.on_message(filters.text & (filters.group | filters.private) & filters.incoming & ~filters.user(ADMINS) & ~filters.chat(SUPPORT_CHAT_ID), group=-5)
async def maintenance_interceptor(client: Client, message: Message):
    if await _is_maintenance(client):
        # একই চ্যাটে মিনিটে একবারের বেশি নোটিশ নয় (স্প্যাম রোধ)
        now = _time.monotonic()
        if now - _notice_at.get(message.chat.id, 0) < 60:
            raise StopPropagation
        _notice_at[message.chat.id] = now
        user_mention = message.from_user.mention if message.from_user else "User"
        await message.reply_text(
            text=script.MAINTENANCE_TXT.format(user_mention),
            parse_mode=enums.ParseMode.HTML
        )
        raise StopPropagation


@Client.on_callback_query(~filters.user(ADMINS) & ~filters.chat(SUPPORT_CHAT_ID), group=-5)
async def maintenance_callback_interceptor(client: Client, query: CallbackQuery):
    if await _is_maintenance(client):
        await query.answer(
            text="⚠️ এই সার্ভিসটি বর্তমানে রক্ষণাবেক্ষণের অধীনে আছে! অনুগ্রহ করে পরে আবার চেষ্টা করুন। 😊",
            show_alert=True
        )
        raise StopPropagation


@Client.on_message(filters.command("maintenance") & filters.user(ADMINS))
async def maintenance_cmd(client: Client, message: Message):
    bot_id = temp.ME or getattr(client.me, "id", None)
    is_maintenance = await db.maintenance_status(bot_id)
    bot_mention = temp.B_LINK or f"@{temp.U_NAME}" or "Auto Filter Bot"

    text, reply_markup = build_maintenance_panel(bot_mention, is_maintenance)
    await message.reply_text(
        text=text,
        reply_markup=reply_markup,
        parse_mode=enums.ParseMode.HTML
    )


@Client.on_callback_query(filters.regex(r"^maintenance_") & filters.user(ADMINS))
async def maintenance_toggle_callback(client: Client, query: CallbackQuery):
    bot_id = temp.ME or getattr(client.me, "id", None)
    action = query.data.split("_")[1]

    if action == "on":
        await db.update_maintenance_status(bot_id, True)
        await query.answer("🟢 রক্ষণাবেক্ষণ মোড চালু হয়েছে!", show_alert=True)
    elif action == "off":
        await db.update_maintenance_status(bot_id, False)
        await query.answer("🔴 রক্ষণাবেক্ষণ মোড বন্ধ হয়েছে!", show_alert=True)
    elif action == "refresh":
        await query.answer("🔄 অবস্থা রিফ্রেশ হয়েছে!")

    # Refresh the UI panel
    is_maintenance = await db.maintenance_status(bot_id)
    bot_mention = temp.B_LINK or f"@{temp.U_NAME}" or "Auto Filter Bot"
    text, reply_markup = build_maintenance_panel(bot_mention, is_maintenance)

    try:
        await query.message.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML
        )
    except MessageNotModified:
        pass
    except Exception as e:
        logger.warning("Error editing maintenance panel: %s", e)
