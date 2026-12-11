import logging
import os
from pyrogram import Client, filters, enums
from pyrogram.errors.exceptions.bad_request_400 import UserNotParticipant
from utils import extract_user, get_file_id
from datetime import datetime
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from database.ia_filterdb import movixuniverse_get_movies, movixuniverse_get_series
from pyrogram.enums import ParseMode

logger = logging.getLogger(__name__)

@Client.on_message(filters.command('id'))
async def showid(client, message):
    chat_type = message.chat.type
    if chat_type == enums.ChatType.PRIVATE:
        user_id = message.chat.id
        first = message.from_user.first_name
        last = message.from_user.last_name or ""
        username = message.from_user.username
        dc_id = message.from_user.dc_id or ""
        await message.reply_text(
            f"<b>➲ প্রথম নাম:</b> {first}\n<b>➲ শেষ নাম:</b> {last}\n<b>➲ ইউজারনেম:</b> {username}\n<b>➲ টেলিগ্রাম আইডি:</b> <code>{user_id}</code>\n<b>➲ ডেটা সেন্টার:</b> <code>{dc_id}</code>"
        )
    elif chat_type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        _id = ""
        _id += (
            "<b>➲ চ্যাট আইডি</b>: "
            f"<code>{message.chat.id}</code>\n"
        )
        if message.reply_to_message:
            _id += (
                "<b>➲ ব্যবহারকারীর আইডি</b>: "
                f"<code>{message.from_user.id if message.from_user else 'Anonymous'}</code>\n"
                "<b>➲ রিপ্লাই দেওয়া ব্যবহারকারীর আইডি</b>: "
                f"<code>{message.reply_to_message.from_user.id if message.reply_to_message.from_user else 'Anonymous'}</code>\n"
            )
            file_info = get_file_id(message.reply_to_message)
        else:
            _id += (
                "<b>➲ ব্যবহারকারীর আইডি</b>: "
                f"<code>{message.from_user.id if message.from_user else 'Anonymous'}</code>\n"
            )
            file_info = get_file_id(message)
        if file_info:
            _id += (
                f"<b>{file_info.message_type}</b>: "
                f"<code>{file_info.file_id}</code>\n"
            )
        await message.reply_text(
            _id
        )

@Client.on_message(filters.command(["info"]))
async def who_is(client, message):
    status_message = await message.reply_text(
        "`ব্যবহারকারীর তথ্য আনা হচ্ছে...`"
    )
    await status_message.edit(
        "`ব্যবহারকারীর তথ্য প্রক্রিয়াকরণ চলছে...`"
    )
    from_user = None
    from_user_id, _ = extract_user(message)
    try:
        from_user = await client.get_users(from_user_id)
    except Exception as error:
        await status_message.edit(str(error))
        return
    if from_user is None:
        return await status_message.edit("কোনো বৈধ user_id / মেসেজ নির্দিষ্ট করা হয়নি")
    message_out_str = ""
    message_out_str += f"<b>➲প্রথম নাম:</b> {from_user.first_name}\n"
    last_name = from_user.last_name or "<b>নেই</b>"
    message_out_str += f"<b>➲শেষ নাম:</b> {last_name}\n"
    message_out_str += f"<b>➲টেলিগ্রাম আইডি:</b> <code>{from_user.id}</code>\n"
    username = from_user.username or "<b>নেই</b>"
    dc_id = from_user.dc_id or "[ব্যবহারকারীর কোনো বৈধ প্রোফাইল ছবি নেই]"
    message_out_str += f"<b>➲ডেটা সেন্টার:</b> <code>{dc_id}</code>\n"
    message_out_str += f"<b>➲ইউজারনেম:</b> @{username}\n"
    message_out_str += f"<b>➲ব্যবহারকারীর লিংক:</b> <a href='tg://user?id={from_user.id}'><b>এখানে ক্লিক করুন</b></a>\n"
    if message.chat.type in ((enums.ChatType.SUPERGROUP, enums.ChatType.CHANNEL)):
        try:
            chat_member_p = await message.chat.get_member(from_user.id)
            joined_date = (
                chat_member_p.joined_date or datetime.now()
            ).strftime("%Y.%m.%d %H:%M:%S")
            message_out_str += (
                "<b>➲এই চ্যাটে যোগ দিয়েছেন:</b> <code>"
                f"{joined_date}"
                "</code>\n"
            )
        except UserNotParticipant:
            pass
    chat_photo = from_user.photo
    if chat_photo:
        local_user_photo = await client.download_media(
            message=chat_photo.big_file_id
        )
        buttons = [[
            InlineKeyboardButton('🔐 বন্ধ করুন', callback_data='close_data', style=enums.ButtonStyle.DANGER)
        ]]
        reply_markup = InlineKeyboardMarkup(buttons)
        await message.reply_photo(
            photo=local_user_photo,
            reply_markup=reply_markup,
            caption=message_out_str,
            parse_mode=enums.ParseMode.HTML,
            disable_notification=True
        )
        os.remove(local_user_photo)
    else:
        buttons = [[
            InlineKeyboardButton('🔐 বন্ধ করুন', callback_data='close_data', style=enums.ButtonStyle.DANGER)
        ]]
        reply_markup = InlineKeyboardMarkup(buttons)
        await message.reply_text(
            text=message_out_str,
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML,
            disable_notification=True
        )
    await status_message.delete()

@Client.on_message(filters.private & filters.command("movies"))
async def movixuniverse_list_movies(client, message):
    try:
        movies = await movixuniverse_get_movies()
        if not movies:
            return await message.reply("❌ সাম্প্রতিক কোনো মুভি পাওয়া যায়নি", parse_mode=ParseMode.HTML)       
        msg = "<b>সর্বশেষ আপলোডের তালিকা ✅</b>\n\n"
        msg += "<b>🎬 মুভি:</b>\n\n"
        msg += "\n".join(f"<b>{i+1}. {m}</b>" for i, m in enumerate(movies))
        await message.reply(msg[:4096], parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Error in movixuniverse_list_movies: {e}")
        await message.reply("একটি ত্রুটি ঘটেছে ☹️", parse_mode=ParseMode.HTML)

@Client.on_message(filters.private & filters.command("series"))
async def movixuniverse_list_series(client, message):
    try:
        series_data = await movixuniverse_get_series()
        if not series_data:
            return await message.reply("❌ সাম্প্রতিক কোনো সিরিজ পাওয়া যায়নি", parse_mode=ParseMode.HTML)       
        msg = "<b>সর্বশেষ আপলোডের তালিকা ✅</b>\n\n"
        msg += "<b>📺 সিরিজ:</b>\n"
        for i, (title, seasons) in enumerate(series_data.items(), 1):
            season_list = ", ".join(f"{s}" for s in seasons)
            msg += f"<b>{i}. {title} - সিজন {season_list}</b>\n"
        await message.reply(msg[:4096], parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.error(f"Error in movixuniverse_list_series: {e}")
        await message.reply("একটি ত্রুটি ঘটেছে ☹️", parse_mode=ParseMode.HTML)
