import logging
import asyncio
import psutil
from time import time
from pyrogram import Client, filters, enums
from pyrogram.types import LinkPreviewOptions, InlineKeyboardButton, InlineKeyboardMarkup
from pyrogram.errors.exceptions.bad_request_400 import MessageTooLong, PeerIdInvalid
from pyrogram.errors import ChatAdminRequired
from info import ADMINS, MULTIPLE_DB, LOG_CHANNEL, OWNER_LNK, MELCOW_PHOTO
from database.users_chats_db import db
from database.ia_filterdb import Media, Media2, db as db_stats, db2 as db2_stats, client as mongo_client, client2 as mongo_client2
from utils import safe_channel_send, get_size, temp, get_settings, get_readable_time
from Script import script
from bot import botStartTime

logger = logging.getLogger(__name__)

"""-----------------------------------------https://t.me/MovixUniverse--------------------------------------"""

@Client.on_message(filters.new_chat_members & filters.group)
async def save_group(client, message):
    movix_check = [u.id for u in message.new_chat_members]
    if temp.ME in movix_check:
        if not await db.get_chat(message.chat.id):
            total=await client.get_chat_members_count(message.chat.id)
            movix_botz = message.from_user.mention if message.from_user else "Anonymous" 
            await safe_channel_send(client, LOG_CHANNEL, script.LOG_TEXT_G.format(message.chat.title, message.chat.id, total, movix_botz))       
            await db.add_chat(message.chat.id, message.chat.title)
        if message.chat.id in temp.BANNED_CHATS:

            buttons = [[InlineKeyboardButton('📌 সহায়তার জন্য যোগাযোগ করুন 📌', url=OWNER_LNK)]]
            reply_markup=InlineKeyboardMarkup(buttons)
            k = await message.reply(text=script.CHAT_RESTRICTED_TXT, reply_markup=reply_markup)
            try:
                await k.pin()
            except Exception:
                pass
            await client.leave_chat(message.chat.id)
            return
        buttons = [[
                    InlineKeyboardButton("👩‍🌾 বটের মালিক 👩‍🌾", url=OWNER_LNK)
                  ]]
        reply_markup=InlineKeyboardMarkup(buttons)
        await message.reply_text(
            text=script.BOT_ADD_TXT.format(message.chat.title),
            reply_markup=reply_markup)
        try:
            if message.from_user:
                await db.connect_group(message.chat.id, message.from_user.id)
        except Exception as e:
            logger.error(f"DB error connecting group: {e}")
    else:
        settings = await get_settings(message.chat.id)

        if settings.get("welcome"):
            for u in message.new_chat_members:
                if temp.MELCOW.get('welcome'):
                    try:
                        await temp.MELCOW['welcome'].delete()
                    except Exception:
                        pass
                try:
                    temp.MELCOW['welcome'] = await message.reply_photo(
                        photo=MELCOW_PHOTO,
                        caption=script.MELCOW_ENG.format(u.mention, message.chat.title),
                        reply_markup=InlineKeyboardMarkup([
                                [
                                    InlineKeyboardButton("📌 সহায়তার জন্য যোগাযোগ করুন 📌", url=OWNER_LNK)
                                ]]),parse_mode=enums.ParseMode.HTML)
                except Exception as e:
                    logger.error("Welcome photo send failed: %s", e)
        if settings.get("auto_delete"):
            await asyncio.sleep(600)
            try:
                if temp.MELCOW.get('welcome'):
                    await temp.MELCOW['welcome'].delete()
                    temp.MELCOW['welcome'] = None 
            except Exception:
                pass
               
@Client.on_message(filters.command('leave') & filters.user(ADMINS))
async def leave_a_chat(client, message):
    if len(message.command) == 1:
        return await message.reply('আমাকে একটি চ্যাট আইডি দিন')
    chat = message.command[1]
    try:
        chat = int(chat)
    except Exception:
        chat = chat
    try:
        buttons = [[
                  InlineKeyboardButton("📌 সহায়তার জন্য যোগাযোগ করুন 📌", url=OWNER_LNK)
                  ]]
        reply_markup=InlineKeyboardMarkup(buttons)
        await client.send_message(
            chat_id=chat,
            text=script.LEAVE_CHAT_TXT,
            reply_markup=reply_markup,
        )

        await client.leave_chat(chat)
        await message.reply(f"চ্যাটটি ছেড়ে দেওয়া হয়েছে `{chat}`")
    except Exception as e:
        await message.reply(f'ত্রুটি - {e}')

@Client.on_message(filters.command('disable') & filters.user(ADMINS))
async def disable_chat(client, message):
    if len(message.command) == 1:
        return await message.reply('আমাকে একটি চ্যাট আইডি দিন')
    r = message.text.split(None)
    if len(r) > 2:
        reason = message.text.split(None, 2)[2]
        chat = message.text.split(None, 2)[1]
    else:
        chat = message.command[1]
        reason = "কোনো কারণ দেওয়া হয়নি"
    try:
        chat_ = int(chat)
    except Exception:
        return await message.reply('আমাকে একটি বৈধ চ্যাট আইডি দিন')
    cha_t = await db.get_chat(int(chat_))
    if not cha_t:
        return await message.reply("ডাটাবেসে চ্যাটটি পাওয়া যায়নি")
    if cha_t['is_disabled']:
        return await message.reply(f"এই চ্যাটটি ইতিমধ্যে নিষ্ক্রিয় করা আছে:\nকারণ-<code> {cha_t['reason']} </code>")
    await db.disable_chat(int(chat_), reason)
    if int(chat_) not in temp.BANNED_CHATS:
        temp.BANNED_CHATS.add(int(chat_))
    await message.reply('চ্যাটটি সফলভাবে নিষ্ক্রিয় করা হয়েছে')
    try:
        buttons = [[
            InlineKeyboardButton('📌 সহায়তার জন্য যোগাযোগ করুন 📌', url=OWNER_LNK)
        ]]
        reply_markup=InlineKeyboardMarkup(buttons)
        await client.send_message(
            chat_id=chat_, 
            text=script.LEAVE_CHAT_TXT + f"\nকারণ : <code>{reason}</code>",
            reply_markup=reply_markup)
        await client.leave_chat(chat_)
    except Exception as e:
        await message.reply(f"ত্রুটি - {e}")


@Client.on_message(filters.command('enable') & filters.user(ADMINS))
async def re_enable_chat(client, message):
    if len(message.command) == 1:
        return await message.reply('আমাকে একটি চ্যাট আইডি দিন')
    chat = message.command[1]
    try:
        chat_ = int(chat)
    except Exception:
        return await message.reply('আমাকে একটি বৈধ চ্যাট আইডি দিন')
    sts = await db.get_chat(int(chat))
    if not sts:
        return await message.reply("ডাটাবেসে চ্যাটটি পাওয়া যায়নি !")
    if not sts.get('is_disabled'):
        return await message.reply('এই চ্যাটটি এখনো নিষ্ক্রিয় করা হয়নি।')
    await db.re_enable_chat(int(chat_))
    if int(chat_) in temp.BANNED_CHATS:
        temp.BANNED_CHATS.remove(int(chat_))
    await message.reply("চ্যাটটি সফলভাবে পুনরায় সক্রিয় করা হয়েছে")


@Client.on_message(filters.command('stats') & filters.user(ADMINS))
async def get_stats(client, message):
    try:
        msg = await message.reply('স্ট্যাটাসের বিবরণ লোড করা হচ্ছে...')
        total_users = await db.total_users_count()
        totl_chats = await db.total_chat_count()
        premium = await db.all_premium_users()
        file1 = await Media.count_documents()
        DB_SIZE = 512 * 1024 * 1024
        
        # Calculate size for Current Primary DB
        dbstats = await db_stats.command("dbStats")
        current_db_size = dbstats['storageSize'] + dbstats['indexSize']

        # Calculate total size for Primary DB Cluster
        dbs = await mongo_client.list_database_names()
        db_size = 0
        for db_name in dbs:
            if db_name in ["admin", "local"]:
                continue
            stats = await mongo_client[db_name].command("dbStats")
            db_size += stats['storageSize'] + stats['indexSize']
            
        free = DB_SIZE - db_size
        uptime = get_readable_time(time() - botStartTime)
        ram = psutil.virtual_memory().percent
        cpu = psutil.cpu_percent()
        
        if not MULTIPLE_DB:
            await msg.edit(script.STATUS_TXT.format(
                total_users, totl_chats, premium, file1, get_size(current_db_size), get_size(db_size), get_size(free), uptime, ram, cpu))                                               
            return
            
        file2 = await Media2.count_documents()
        
        # Calculate size for Current Secondary DB
        db2stats = await db2_stats.command("dbStats")
        current_db2_size = db2stats['storageSize'] + db2stats['indexSize']

        # Calculate total size for Secondary DB Cluster
        dbs2 = await mongo_client2.list_database_names()
        db2_size = 0
        for db_name in dbs2:
            if db_name in ["admin", "local"]:
                continue
            stats = await mongo_client2[db_name].command("dbStats")
            db2_size += stats['storageSize'] + stats['indexSize']
            
        free2 = DB_SIZE - db2_size
        
        await msg.edit(script.MULTI_STATUS_TXT.format(
            total_users, totl_chats, premium, file1, get_size(current_db_size), get_size(db_size), get_size(free),
            file2, get_size(current_db2_size), get_size(db2_size), get_size(free2), 
            uptime, ram, cpu, (int(file1) + int(file2))
            ))
    except Exception as e:
       logger.error("Error In stats: %s", e)        

@Client.on_message(filters.command('invite') & filters.user(ADMINS))
async def gen_invite(client, message):
    if len(message.command) == 1:
        return await message.reply('আমাকে একটি চ্যাট আইডি দিন')
    chat = message.command[1]
    try:
        chat = int(chat)
    except Exception:
        return await message.reply('আমাকে একটি বৈধ চ্যাট আইডি দিন')
    try:
        link = await client.create_chat_invite_link(chat)
    except ChatAdminRequired:
        return await message.reply("আমন্ত্রণ লিংক তৈরি করা যায়নি, আমার পর্যাপ্ত অধিকার নেই।")
    except Exception as e:
        return await message.reply(f'ত্রুটি {e}')
    await message.reply(f'এই নিন আপনার আমন্ত্রণ লিংক {link.invite_link}')

@Client.on_message(filters.command('ban') & filters.user(ADMINS))
async def ban_a_user(client, message):
    if len(message.command) == 1:
        return await message.reply('আমাকে একটি ব্যবহারকারী আইডি / ইউজারনেম দিন')
    r = message.text.split(None)
    if len(r) > 2:
        reason = message.text.split(None, 2)[2]
        chat = message.text.split(None, 2)[1]
    else:
        chat = message.command[1]
        reason = "কোনো কারণ দেওয়া হয়নি"
    try:
        chat = int(chat)
    except Exception:
        pass
    try:
        k = await client.get_users(chat)
    except PeerIdInvalid:
        return await message.reply("এটি একটি অবৈধ ব্যবহারকারী, নিশ্চিত করুন আমি আগে তার সঙ্গে পরিচিত হয়েছি।")
    except IndexError:
        return await message.reply("এটি একটি চ্যানেল হতে পারে, নিশ্চিত করুন এটি একজন ব্যবহারকারী।")
    except Exception as e:
        return await message.reply(f'ত্রুটি - {e}')
    else:
        if str(k.id) in {str(admin) for admin in ADMINS}:
            return await message.reply(f"ভালো চেষ্টা 😏 {k.mention} আমার অ্যাডমিন। বসকে ব্যান করা যাবে না!")
        jar = await db.get_ban_status(k.id)
        if jar['is_banned']:
            return await message.reply(f"{k.mention} ইতিমধ্যে ব্যান করা আছে\nকারণ: {jar['ban_reason']}")
        await db.ban_user(k.id, reason)
        if k.id not in temp.BANNED_USERS:
            temp.BANNED_USERS.add(k.id)
        await message.reply(f"{k.mention}-কে সফলভাবে ব্যান করা হয়েছে")


    
@Client.on_message(filters.command('unban') & filters.user(ADMINS))
async def unban_a_user(client, message):
    if len(message.command) == 1:
        return await message.reply('আমাকে একটি ব্যবহারকারী আইডি / ইউজারনেম দিন')
    chat = message.command[1]
    try:
        chat = int(chat)
    except Exception:
        pass
    try:
        k = await client.get_users(chat)
    except PeerIdInvalid:
        return await message.reply("এটি একটি অবৈধ ব্যবহারকারী, নিশ্চিত করুন আমি আগে তার সঙ্গে পরিচিত হয়েছি।")
    except IndexError:
        return await message.reply("এটি একটি চ্যানেল হতে পারে, নিশ্চিত করুন এটি একজন ব্যবহারকারী।")
    except Exception as e:
        return await message.reply(f'ত্রুটি - {e}')
    else:
        jar = await db.get_ban_status(k.id)
        if not jar['is_banned']:
            return await message.reply(f"{k.mention} এখনো ব্যান করা হয়নি।")
        await db.remove_ban(k.id)
        if k.id in temp.BANNED_USERS:
            temp.BANNED_USERS.remove(k.id)
        await message.reply(f"{k.mention}-এর ব্যান সফলভাবে তুলে নেওয়া হয়েছে")


    
@Client.on_message(filters.command('users') & filters.user(ADMINS))
async def list_users(client, message):
    movixuniverse = await message.reply('ব্যবহারকারীদের তালিকা আনা হচ্ছে')
    users = await db.get_all_users()
    out = "ডাটাবেসে সংরক্ষিত ব্যবহারকারীরা হলেন:\n\n"
    async for user in users:
        out += f"<a href=tg://user?id={user['id']}>{user['name']}</a>"
        if user['ban_status']['is_banned']:
            out += '( ব্যান করা ব্যবহারকারী )'
        out += '\n'
    try:
        await movixuniverse.edit_text(out)
    except MessageTooLong:
        with open('users.txt', 'w+', encoding='utf-8') as outfile:
            outfile.write(out)
        await message.reply_document('users.txt', caption="ব্যবহারকারীদের তালিকা")

@Client.on_message(filters.command('chats') & filters.user(ADMINS))
async def list_chats(client, message):
    movixuniverse = await message.reply('চ্যাটের তালিকা আনা হচ্ছে')
    chats = await db.get_all_chats()
    out = "ডাটাবেসে সংরক্ষিত চ্যাটগুলো হলো:\n\n"
    async for chat in chats:
        out += f"**শিরোনাম:** `{chat['title']}`\n**- ID:** `{chat['id']}`"
        if chat['chat_status']['is_disabled']:
            out += '( নিষ্ক্রিয় চ্যাট )'
        out += '\n'
    try:
        await movixuniverse.edit_text(out)
    except MessageTooLong:
        with open('chats.txt', 'w+', encoding='utf-8') as outfile:
            outfile.write(out)
        await message.reply_document('chats.txt', caption="চ্যাটের তালিকা")


@Client.on_message(filters.command('group_cmd'))
async def group_commands(client, message):
    await message.reply_text(script.GROUP_CMD, link_preview_options=LinkPreviewOptions(is_disabled=True))

@Client.on_message(filters.command('admin_cmd') & filters.user(ADMINS))
async def admin_commands(client, message):
    await message.reply_text(script.ADMIN_CMD, link_preview_options=LinkPreviewOptions(is_disabled=True))
    
