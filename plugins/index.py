import logging
import time
import re
import asyncio
from pyrogram import Client, filters, enums
from pyrogram.errors.exceptions.bad_request_400 import ChannelInvalid, ChatAdminRequired, UsernameInvalid, UsernameNotModified, ChannelPrivate
from pyrogram.errors import FloodWait, MessageNotModified
from info import ADMINS, INDEX_REQ_CHANNEL as LOG_CHANNEL
from database.ia_filterdb import save_file
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from utils import temp, get_readable_time, safe_channel_send
from math import ceil

logger = logging.getLogger(__name__)

lock = asyncio.Lock()

@Client.on_callback_query(filters.regex(r'^index'))
async def index_files(client, query):
    if query.from_user.id not in ADMINS:
        return await query.answer('শুধু অ্যাডমিনরাই এটি করতে পারবেন।', show_alert=True)
    if query.data.startswith('index_cancel'):
        temp.CANCEL = True
        return await query.answer("ইনডেক্সিং বাতিল করা হচ্ছে")
    _, dream, chat, lst_msg_id, from_user = query.data.split("#")
    if dream == 'reject':
        await query.message.delete()
        await client.send_message(int(from_user),
                               f'{chat} ইনডেক্স করার আপনার জমা দেওয়া অনুরোধ আমাদের মডারেটররা বাতিল করেছেন।',
                               reply_to_message_id=int(lst_msg_id))
        return

    if lock.locked():
        return await query.answer('আগের প্রক্রিয়া শেষ হওয়া পর্যন্ত অপেক্ষা করুন।', show_alert=True)
    msg = query.message

    await query.answer('প্রক্রিয়াকরণ চলছে...⏳', show_alert=True)
    if int(from_user) not in ADMINS:
        await client.send_message(int(from_user),
                               f'{chat} ইনডেক্স করার আপনার জমা দেওয়া অনুরোধ আমাদের মডারেটররা গ্রহণ করেছেন এবং শীঘ্রই যোগ করা হবে।',
                               reply_to_message_id=int(lst_msg_id))
    await msg.edit(
        "ইনডেক্সিং শুরু হচ্ছে",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton('বাতিল', callback_data='index_cancel')]]
        )
    )
    try:
        chat = int(chat)
    except Exception:
        chat = chat
    await index_files_to_db(int(lst_msg_id), chat, msg, client)


@Client.on_message((filters.forwarded | (filters.regex(r"(https://)?(t\.me/|telegram\.me/|telegram\.dog/)(c/)?(\d+|[a-zA-Z_0-9]+)/(\d+)$")) & filters.text ) & filters.private & filters.incoming)
async def send_for_index(client, message):
    if message.text:
        regex = re.compile(r"(https://)?(t\.me/|telegram\.me/|telegram\.dog/)(c/)?(\d+|[a-zA-Z_0-9]+)/(\d+)$")
        match = regex.match(message.text)
        if not match:
            return await message.reply('ভুল লিংক')
        chat_id = match.group(4)
        last_msg_id = int(match.group(5))
        if chat_id.isnumeric():
            chat_id  = int(("-100" + chat_id))
    elif message.forward_from_chat and message.forward_from_chat.type == enums.ChatType.CHANNEL:
        last_msg_id = message.forward_from_message_id
        chat_id = message.forward_from_chat.username or message.forward_from_chat.id
    else:
        return
    try:
        await client.get_chat(chat_id)
    except (ChannelInvalid, ChannelPrivate):
        return await message.reply('এটি একটি প্রাইভেট চ্যানেল / গ্রুপ হতে পারে। ফাইল ইনডেক্স করতে আমাকে সেখানে অ্যাডমিন করুন।')
    except (UsernameInvalid, UsernameNotModified):
        return await message.reply('ভুল লিংক দেওয়া হয়েছে।')
    except Exception as e:
        logger.exception("Error checking chat for index: %s", e)
        return await message.reply(f'ত্রুটি - {e}')
    try:
        k = await client.get_messages(chat_id, last_msg_id)
    except Exception:
        return await message.reply('চ্যানেলটি প্রাইভেট হলে নিশ্চিত করুন যে আমি চ্যানেলে অ্যাডমিন আছি।')
    if k.empty:
        return await message.reply('এটি একটি গ্রুপ হতে পারে এবং আমি গ্রুপের অ্যাডমিন নই।')

    if message.from_user.id in ADMINS:
        buttons = [
            [InlineKeyboardButton('হ্যাঁ', callback_data=f'index#accept#{chat_id}#{last_msg_id}#{message.from_user.id}')],
            [InlineKeyboardButton('বন্ধ করুন', callback_data='close_data', style=enums.ButtonStyle.DANGER)]
        ]
        reply_markup = InlineKeyboardMarkup(buttons)
        return await message.reply(
            f'আপনি কি এই চ্যানেল/ গ্রুপ ইনডেক্স করতে চান ?\n\nচ্যাট আইডি/ ইউজারনেম: <code>{chat_id}</code>\nশেষ মেসেজ আইডি: <code>{last_msg_id}</code>\n\nসেটস্কিপ দরকার 👉🏻 /setskip',
            reply_markup=reply_markup)

    if type(chat_id) is int:
        try:
            link = (await client.create_chat_invite_link(chat_id)).invite_link
        except ChatAdminRequired:
            return await message.reply('নিশ্চিত করুন যে আমি চ্যাটে অ্যাডমিন আছি এবং ব্যবহারকারীদের ইনভাইট করার অনুমতি আছে।')
    else:
        link = f"@{message.forward_from_chat.username}"
    buttons = [
        [InlineKeyboardButton('ইনডেক্স গ্রহণ করুন', callback_data=f'index#accept#{chat_id}#{last_msg_id}#{message.from_user.id}')],
        [InlineKeyboardButton('ইনডেক্স বাতিল করুন', callback_data=f'index#reject#{chat_id}#{message.id}#{message.from_user.id}')]
    ]
    reply_markup = InlineKeyboardMarkup(buttons)
    _idx_text = f'#IndexRequest\n\nBy : {message.from_user.mention} (<code>{message.from_user.id}</code>)\nChat ID/ Username - <code> {chat_id}</code>\nLast Message ID - <code>{last_msg_id}</code>\nInviteLink - {link}'
    _sent = await safe_channel_send(client, LOG_CHANNEL, _idx_text, reply_markup=reply_markup)
    if not _sent:
        for _admin in ADMINS:
            try:
                await client.send_message(_admin, _idx_text, reply_markup=reply_markup)
            except Exception:
                continue
    await message.reply('আপনার অবদানের জন্য ধন্যবাদ, আমাদের মডারেটররা ফাইলগুলো যাচাই করা পর্যন্ত অপেক্ষা করুন।')


@Client.on_message(filters.command('setskip') & filters.user(ADMINS))
async def set_skip_number(client, message):
    if len(message.command) > 1:
        try:
            skip = int(message.command[1])
        except ValueError:
            return await message.reply("স্কিপ নম্বর একটি পূর্ণসংখ্যা হতে হবে।")
        await message.reply(f"সফলভাবে SKIP নম্বর {skip} হিসেবে সেট করা হয়েছে")
        temp.CURRENT = int(skip)
    else:
        await message.reply("আমাকে একটি স্কিপ নম্বর দিন")

def get_progress_bar(percent, length=10):
    """Creates an emoji-based progress bar."""
    filled = int(length * percent / 100)
    unfilled = length - filled
    return '🟩' * filled + '⬜️' * unfilled

async def index_files_to_db(lst_msg_id, chat, msg, client):
    total_files = 0
    duplicate = 0
    errors = 0
    deleted = 0
    no_media = 0
    unsupported = 0
    BATCH_SIZE = 200
    start_time = time.time()

    async with lock:
        try:
            current = temp.CURRENT
            temp.CANCEL = False
            total_messages = lst_msg_id
            total_fetch = lst_msg_id - current
            if total_messages <= 0:
                await msg.edit(
                    "🚫 ইনডেক্স করার মতো কোনো মেসেজ নেই।",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('বন্ধ করুন', callback_data='close_data', style=enums.ButtonStyle.DANGER)]])
                )
                return
            batches = ceil(total_messages / BATCH_SIZE)
            batch_times = []
            await msg.edit(
                f"📊 ইনডেক্সিং শুরু হচ্ছে......\n"
                f"💬 মোট মেসেজ: <code>{total_messages}</code>\n"
                f"📋 মোট ফেচ: <code> {total_fetch}</code>\n"
                f"⏰ অতিবাহিত সময়: <code>{get_readable_time(time.time() - start_time)}</code>",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('বাতিল', callback_data='index_cancel')]])
            )
            for batch in range(batches):
                if temp.CANCEL:
                    break
                batch_start = time.time()
                start_id = current + 1
                end_id = min(current + BATCH_SIZE, lst_msg_id)
                message_ids = range(start_id, end_id + 1)
                try:
                    messages = await client.get_messages(chat, list(message_ids))
                    if not isinstance(messages, list):
                        messages = [messages]
                except Exception:
                    errors += len(message_ids)
                    current += len(message_ids)
                    continue
                save_tasks = []
                for message in messages:
                    current += 1
                    try:
                        if message.empty:
                            deleted += 1
                            continue
                        elif not message.media:
                            no_media += 1
                            continue
                        elif message.media not in [enums.MessageMediaType.VIDEO, enums.MessageMediaType.AUDIO, enums.MessageMediaType.DOCUMENT]:
                            unsupported += 1
                            continue
                        media = getattr(message, message.media.value, None)
                        if not media:
                            unsupported += 1
                            continue
                        media.file_type = message.media.value
                        media.caption = message.caption
                        save_tasks.append(save_file(media))

                    except Exception:
                        errors += 1
                        continue
                results = await asyncio.gather(*save_tasks, return_exceptions=True)
                for result in results:
                    if isinstance(result, Exception):
                        errors += 1
                    else:
                        ok, code = result
                        if ok:
                            total_files += 1
                        elif code == 0:
                            duplicate += 1
                        elif code == 2:
                            errors += 1
                batch_time = time.time() - batch_start
                batch_times.append(batch_time)
                elapsed = time.time() - start_time
                progress = current - temp.CURRENT
                percentage = (progress / total_fetch) * 100 if total_fetch > 0 else 100
                avg_batch_time = sum(batch_times) / len(batch_times) if batch_times else 1
                eta = (total_fetch - progress) / BATCH_SIZE * avg_batch_time
                progress_bar = get_progress_bar(int(percentage))
                try:
                    await msg.edit(
                        f"📊 ইনডেক্সিং অগ্রগতি 📦 ব্যাচ {batch + 1}/{batches}\n"
                        f"{progress_bar} <code>{percentage:.1f}%</code>\n\n"
                        f"মোট মেসেজ: <code>{total_messages}</code>\n"
                        f"মোট ফেচ হয়েছে: <code>{total_fetch}</code>\n"
                        f"ফেচ হয়েছে: <code>{current}</code>\n"
                        f"সংরক্ষিত: <code>{total_files}</code>\n"
                        f"ডুপ্লিকেট: <code>{duplicate}</code>\n"
                        f"মুছে ফেলা: <code>{deleted}</code>\n"
                        f"মিডিয়া নয়: <code>{no_media + unsupported}</code> (অসমর্থিত: <code>{unsupported}</code>)\n"
                        f"ত্রুটি: <code>{errors}</code>\n"
                        f"⏱️ অতিবাহিত সময়: <code>{get_readable_time(elapsed)}</code>\n"
                        f"⏰ আনুমানিক বাকি সময়: <code>{get_readable_time(eta)}</code>",
                        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('বাতিল', callback_data='index_cancel')]])
                    )
                except FloodWait as e:
                    await asyncio.sleep(e.value)
                except (MessageNotModified, Exception):
                    pass
            elapsed = time.time() - start_time
            status_title = "🛑 ইনডেক্সিং বাতিল হয়েছে!" if temp.CANCEL else "✅ ইনডেক্সিং সম্পন্ন হয়েছে!"
            await msg.edit(
                f"{status_title}\n"
                f"মোট মেসেজ: <code>{total_messages}</code>\n"
                f"মোট ফেচ হয়েছে: <code>{total_fetch}</code>\n"
                f"ফেচ হয়েছে: <code>{current}</code>\n"
                f"সংরক্ষিত: <code>{total_files}</code>\n"
                f"ডুপ্লিকেট: <code>{duplicate}</code>\n"
                f"মুছে ফেলা: <code>{deleted}</code>\n"
                f"মিডিয়া নয়: <code>{no_media + unsupported}</code> (অসমর্থিত: <code>{unsupported}</code>)\n"
                f"ত্রুটি: <code>{errors}</code>\n"
                f"⏱️ অতিবাহিত সময়: <code>{get_readable_time(elapsed)}</code>",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('বন্ধ করুন', callback_data='close_data', style=enums.ButtonStyle.DANGER)]])
            )
        except Exception as e:
            await msg.edit(
                f"❌ ত্রুটি: <code>{e}</code>",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('বন্ধ করুন', callback_data='close_data', style=enums.ButtonStyle.DANGER)]])
            )
