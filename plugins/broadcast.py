import datetime
import time
import os
import asyncio
import logging
from pyrogram import Client, filters, enums
from pyrogram.errors.exceptions.bad_request_400 import MessageTooLong
from database.users_chats_db import db
from info import ADMINS
from utils import users_broadcast, groups_broadcast, temp, get_readable_time, clear_junk, junk_group
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

logger = logging.getLogger(__name__)

async def _safe_edit(msg, text, **kwargs):
    try:
        await msg.edit(text, **kwargs)
    except Exception:
        pass  # FloodWait/MessageNotModified হলে ব্রডকাস্ট থামবে না


lock = asyncio.Lock()

@Client.on_callback_query(filters.regex(r'^broadcast_cancel'))
async def broadcast_cancel(client, query):
    _, target = query.data.split("#", 1)
    if target == 'users':
        temp.B_USERS_CANCEL = True
        await query.message.edit("🛑 ব্যবহারকারীদের ব্রডকাস্ট বাতিল করার চেষ্টা করা হচ্ছে...")
    elif target == 'groups':
        temp.B_GROUPS_CANCEL = True
        await query.message.edit("🛑 গ্রুপগুলোর ব্রডকাস্ট বাতিল করার চেষ্টা করা হচ্ছে...")

@Client.on_message(filters.command("broadcast") & filters.user(ADMINS) & filters.private)
async def broadcast_users(client, message):
    if not message.reply_to_message:
        return await message.reply("<b>ব্রডকাস্ট করতে একটি মেসেজে রিপ্লাই দিন।</b>",parse_mode=enums.ParseMode.HTML)
    if lock.locked():
        return await message.reply("⚠️ আরেকটি ব্রডকাস্ট চলছে। অনুগ্রহ করে অপেক্ষা করুন...")
    ask = await message.reply(
        "<b>আপনি কি এই মেসেজটি ব্যবহারকারীদের কাছে পিন করতে চান?</b>",
        reply_markup=ReplyKeyboardMarkup([["Yes", "No"]], one_time_keyboard=True, resize_keyboard=True)
    )
    try:
        movixuniverse_user_response = await client.listen(chat_id=message.chat.id, user_id=message.from_user.id, timeout=60)
    except asyncio.TimeoutError:
        await ask.delete()
        return await message.reply("❌ সময় শেষ। ব্রডকাস্ট বাতিল করা হয়েছে।")
    await ask.delete()
    if not movixuniverse_user_response.text or movixuniverse_user_response.text not in ("Yes", "No"):
        return await message.reply("❌ ভুল ইনপুট। ব্রডকাস্ট বাতিল করা হয়েছে।")

    is_pin = movixuniverse_user_response.text == "Yes"
    b_msg = message.reply_to_message
    users = [user async for user in await db.get_all_users()]
    total_users = len(users)
    movixuniverse_status_msg = await message.reply_text("📤 <b>আপনার মেসেজ ব্রডকাস্ট করা হচ্ছে...</b>")
    success = blocked = deleted = failed = 0
    start_time = time.time()
    cancelled = False

    async def send(user):
        try:
            _, result = await users_broadcast(int(user["id"]), b_msg, is_pin)
            return result
        except Exception:
            logger.exception(f"Error sending broadcast to {user['id']}")
            return "Error"

    async with lock:
        for i in range(0, total_users, 100):
            if temp.B_USERS_CANCEL:
                temp.B_USERS_CANCEL = False
                cancelled = True
                break
            batch = users[i:i + 100]
            results = await asyncio.gather(*[send(user) for user in batch])

            for res in results:
                if res == "Success":
                    success += 1
                elif res == "Blocked":
                    blocked += 1
                elif res == "Deleted":
                    deleted += 1
                elif res == "Error":
                    failed += 1

            done = i + len(batch)
            elapsed = get_readable_time(time.time() - start_time)
            await _safe_edit(movixuniverse_status_msg, 
                f"📣 <b>ব্রডকাস্ট অগ্রগতি....:</b>\n\n"
                f"👥 মোট: <code>{total_users}</code>\n"
                f"✅ সম্পন্ন: <code>{done}</code>\n"
                f"📬 সফল: <code>{success}</code>\n"
                f"⛔ ব্লক করা: <code>{blocked}</code>\n"
                f"🗑️ মুছে ফেলা: <code>{deleted}</code>\n"
                f"⏱️ সময়: {elapsed}",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("❌ বাতিল", callback_data="broadcast_cancel#users")]
                ])
            )
            await asyncio.sleep(0.1)
    elapsed = get_readable_time(time.time() - start_time)
    final_status = (
        f"{'❌ <b>ব্রডকাস্ট বাতিল করা হয়েছে।</b>' if cancelled else '✅ <b>ব্রডকাস্ট সম্পন্ন হয়েছে।</b>'}\n\n"
        f"🕒 সময়: {elapsed}\n"
        f"👥 মোট: <code>{total_users}</code>\n"
        f"📬 সফল: <code>{success}</code>\n"
        f"⛔ ব্লক করা: <code>{blocked}</code>\n"
        f"🗑️ মুছে ফেলা: <code>{deleted}</code>\n"
        f"❌ ব্যর্থ: <code>{failed}</code>"
    )
    await _safe_edit(movixuniverse_status_msg, final_status)


@Client.on_message(filters.command("grp_broadcast") & filters.user(ADMINS) & filters.private)
async def broadcast_group(client, message):
    if not message.reply_to_message:
        return await message.reply("<b>গ্রুপ ব্রডকাস্ট করতে একটি মেসেজে রিপ্লাই দিন।</b>", parse_mode=enums.ParseMode.HTML)
    ask = await message.reply(
        "<b>আপনি কি এই মেসেজটি গ্রুপগুলোতে পিন করতে চান?</b>",
        reply_markup=ReplyKeyboardMarkup([["Yes", "No"]], one_time_keyboard=True, resize_keyboard=True)
    )
    try:
        movixuniverse_user_response = await client.listen(chat_id=message.chat.id, user_id=message.from_user.id, timeout=60)
    except asyncio.TimeoutError:
        await ask.delete()
        return await message.reply("❌ সময় শেষ। ব্রডকাস্ট বাতিল করা হয়েছে।")
    await ask.delete()
    if not movixuniverse_user_response.text or movixuniverse_user_response.text not in ("Yes", "No"):
        return await message.reply("❌ ভুল ইনপুট। ব্রডকাস্ট বাতিল করা হয়েছে।")
    is_pin = movixuniverse_user_response.text == "Yes"
    b_msg = message.reply_to_message
    chats = await db.get_all_chats()
    total_chats = await db.total_chat_count()
    movixuniverse_status_msg = await message.reply_text("📤 <b>আপনার মেসেজ গ্রুপগুলোতে ব্রডকাস্ট করা হচ্ছে...</b>")
    start_time = time.time()
    done = success = failed = 0
    cancelled = False

    async with lock:
        async for chat in chats:
            time_taken = get_readable_time(time.time() - start_time)
            if temp.B_GROUPS_CANCEL:
                temp.B_GROUPS_CANCEL = False
                cancelled = True
                break
            try:
                sts = await groups_broadcast(int(chat['id']), b_msg, is_pin)
            except Exception:
                logger.exception(f"Error broadcasting to group {chat['id']}")
                sts = 'Error'
            if sts == "Success":
                success += 1
            else:
                failed += 1
            done += 1
            if done % 10 == 0:
                btn = [[InlineKeyboardButton("❌ বাতিল", callback_data="broadcast_cancel#groups")]]
                await _safe_edit(movixuniverse_status_msg, 
                    f"📣 <b>গ্রুপ ব্রডকাস্ট অগ্রগতি:</b>\n\n"
                    f"👥 মোট গ্রুপ: <code>{total_chats}</code>\n"
                    f"✅ সম্পন্ন: <code>{done} / {total_chats}</code>\n"
                    f"📬 সফল: <code>{success}</code>\n"
                    f"❌ ব্যর্থ: <code>{failed}</code>",
                    reply_markup=InlineKeyboardMarkup(btn)
                )
    time_taken = get_readable_time(time.time() - start_time)
    movixuniverse_text = (
        f"{'❌ <b>গ্রুপ ব্রডকাস্ট বাতিল করা হয়েছে!</b>' if cancelled else '✅ <b>গ্রুপ ব্রডকাস্ট সম্পন্ন হয়েছে।</b>'}\n"
        f"⏱️ সম্পন্ন হয়েছে {time_taken} সময়ে\n\n"
        f"👥 মোট গ্রুপ: <code>{total_chats}</code>\n"
        f"✅ সম্পন্ন: <code>{done} / {total_chats}</code>\n"
        f"📬 সফল: <code>{success}</code>\n"
        f"❌ ব্যর্থ: <code>{failed}</code>"
    )
    try:
        await _safe_edit(movixuniverse_status_msg, movixuniverse_text)
    except MessageTooLong:
        with open("reason.txt", "w+") as outfile:
            outfile.write(str(failed))
        await message.reply_document(
            "reason.txt", caption=movixuniverse_text
        )
        os.remove("reason.txt")

@Client.on_message(filters.command("clear_junk") & filters.user(ADMINS))
async def remove_junkuser__db(client, message):
    users = await db.get_all_users()
    b_msg = message 
    sts = await message.reply_text('চলমান আছে.... অনুগ্রহ করে অপেক্ষা করুন')   
    start_time = time.time()
    total_users = await db.total_users_count()
    blocked = 0
    deleted = 0
    failed = 0
    done = 0
    async for user in users:
        pti, sh = await clear_junk(int(user['id']), b_msg)
        if not pti:
            if sh == "Blocked":
                blocked+=1
            elif sh == "Deleted":
                deleted += 1
            elif sh == "Error":
                failed += 1
        done += 1
        if not done % 50:
            await sts.edit(f"চলমান:\n\nমোট ব্যবহারকারী {total_users}\nসম্পন্ন: {done} / {total_users}\nব্লক করা: {blocked}\nমুছে ফেলা: {deleted}")    
    time_taken = datetime.timedelta(seconds=int(time.time()-start_time))
    await sts.delete()
    await client.send_message(message.chat.id, f"সম্পন্ন:\n{time_taken} সেকেন্ডে সম্পন্ন হয়েছে।\n\nমোট ব্যবহারকারী {total_users}\nসম্পন্ন: {done} / {total_users}\nব্লক করা: {blocked}\nমুছে ফেলা: {deleted}")

@Client.on_message(filters.command(["junk_group", "clear_junk_group"]) & filters.user(ADMINS))
async def junk_clear_group(client, message):
    groups = await db.get_all_chats()
    if not groups:
        grp = await message.reply_text("❌ জাঙ্ক গ্রুপ পরিষ্কার করার জন্য কোনো গ্রুপ পাওয়া যায়নি।")
        await asyncio.sleep(60)
        await grp.delete()
        return
    b_msg = message
    sts = await message.reply_text(text='..............')
    start_time = time.time()
    total_groups = await db.total_chat_count()
    done = 0
    failed = ""
    deleted = 0
    async for group in groups:
        pti, sh, ex = await junk_group(int(group['id']), b_msg)        
        if not pti:
            if sh == "deleted":
                deleted+=1 
                failed += ex 
                try:
                    await client.leave_chat(int(group['id']))
                except Exception as e:
                    logger.warning("%s > %s", e, group['id'])  
        done += 1
        if not done % 50:
            await sts.edit(f"চলমান:\n\nমোট গ্রুপ {total_groups}\nসম্পন্ন: {done} / {total_groups}\nমুছে ফেলা: {deleted}")    
    time_taken = datetime.timedelta(seconds=int(time.time()-start_time))
    await sts.delete()
    try:
        await client.send_message(message.chat.id, f"সম্পন্ন:\n{time_taken} সেকেন্ডে সম্পন্ন হয়েছে।\n\nমোট গ্রুপ {total_groups}\nসম্পন্ন: {done} / {total_groups}\nমুছে ফেলা: {deleted}\n\nব্যর্থতার কারণ:- {failed}")    
    except MessageTooLong:
        with open('junk.txt', 'w+') as outfile:
            outfile.write(failed)
        await message.reply_document('junk.txt', caption=f"সম্পন্ন:\n{time_taken} সেকেন্ডে সম্পন্ন হয়েছে।\n\nমোট গ্রুপ {total_groups}\nসম্পন্ন: {done} / {total_groups}\nমুছে ফেলা: {deleted}")
        os.remove("junk.txt")
