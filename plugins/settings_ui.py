import logging
import asyncio
from pyrogram import Client, filters, enums
from pyrogram.types import LinkPreviewOptions, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import MessageNotModified, FloodWait
from info import IS_VERIFY, LOG_CHANNEL, CUSTOM_FILE_CAPTION
from utils import safe_channel_send, get_settings, save_group_settings, delete_group_setting, is_check_admin
from database.users_chats_db import db

logger = logging.getLogger(__name__)

async def get_invite_link(client, grp_id):
    try:
        return await client.export_chat_invite_link(int(grp_id))
    except Exception:
        try:
            chat = await client.get_chat(int(grp_id))
            return chat.invite_link or "None"
        except Exception:
            return "None"

@Client.on_callback_query(filters.regex(r'^verification_setgs'))
async def handle_verification_menu(client, query):
    grp_id = query.data.split("#")[-1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    settings = await get_settings(int(grp_id))
    is_verified = settings.get('is_verify', IS_VERIFY)
    verified_str = "চালু" if is_verified else "বন্ধ"

    btn = [[
        InlineKeyboardButton('বন্ধ করুন' if is_verified else 'চালু করুন', callback_data=f'toggleverify#is_verify#{is_verified}#{grp_id}'),
    ],[
        InlineKeyboardButton('শর্টনার', callback_data=f'changeshortner#{grp_id}'),
    ],[
        InlineKeyboardButton('যাচাইকরণের ব্যবধান', callback_data=f'changetime#{grp_id}'),
    ],[
        InlineKeyboardButton('টিউটোরিয়াল', callback_data=f'changetutorial#{grp_id}')
    ],[
        InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'grp_pm#{grp_id}')
    ]]

    text = (
        "<b>অ্যাডভান্সড সেটিংস মোড 📳\n\n"
        "এখান থেকে আপনি শর্টনারের মান এবং যাচাইকরণের ব্যবধান কাস্টমাইজ করতে পারবেন ✅\n"
        "নিচে থেকে বেছে নিন 👇\n\n"
        f"✅ যাচাইকরণের অবস্থা : {verified_str}</b>"
    )

    try:
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^log_setgs'))
async def handle_log_channel_menu(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    settings = await get_settings(int(grp_id))
    log_channel_id = settings.get('log')
    log_display = f"<code>{log_channel_id}</code>" if log_channel_id else "সেট করা হয়নি"

    btn = [[
        InlineKeyboardButton('লগ পরিবর্তন করুন', callback_data=f'changelog#{grp_id}'),
        InlineKeyboardButton('লগ সরান', callback_data=f'removelog#{grp_id}', style=enums.ButtonStyle.DANGER),
    ],[
        InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'grp_pm#{grp_id}')
    ]]

    text = (
        "<b>অ্যাডভান্সড সেটিংস মোড 📳\n\n"
        "এখান থেকে আপনি লগ চ্যানেলের মান কাস্টমাইজ করতে পারবেন ✅\n"
        "নিচে থেকে বেছে নিন 👇\n\n"
        f"📝 লগ চ্যানেল : {log_display}</b>"
    )
    try:
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^fsub_setgs'))
async def handle_forcesub_menu(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    settings = await get_settings(int(grp_id))
    fsub_list = settings.get('fsub')
    if fsub_list and isinstance(fsub_list, list):
         fsub_str = "\n".join([f"<code>{id}</code>" for id in fsub_list])
    elif fsub_list:
         fsub_str = f"<code>{fsub_list}</code>"
    else:
         fsub_str = "সেট করা হয়নি"

    btn = [[
        InlineKeyboardButton('FSub সেট করুন', callback_data=f'set_fsub_ui#{grp_id}'),
        InlineKeyboardButton('FSub সরান', callback_data=f'remove_fsub_ui#{grp_id}', style=enums.ButtonStyle.DANGER),
    ],[
        InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'grp_pm#{grp_id}')
    ]]

    text = (
        "<b>অ্যাডভান্সড সেটিংস মোড 📳\n\n"
        "এখান থেকে আপনি FSub চ্যানেলের মান কাস্টমাইজ করতে পারবেন ✅\n"
        "নিচে থেকে বেছে নিন 👇\n\n"
        f"🚫 FSub চ্যানেল : \n{fsub_str}</b>"
    )
    try:
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^caption_setgs'))
async def handle_custom_caption_menu(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    settings = await get_settings(int(grp_id))
    caption = settings.get('caption', CUSTOM_FILE_CAPTION)
    caption_text = f"<code>{caption}</code>" if caption else "সেট করা হয়নি"

    btn = [[
        InlineKeyboardButton('কাস্টম ক্যাপশন', callback_data=f'changecaption#{grp_id}'),
        InlineKeyboardButton('ক্যাপশন সরান', callback_data=f'removecaption#{grp_id}', style=enums.ButtonStyle.DANGER)
    ],[
        InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'grp_pm#{grp_id}')
    ]]

    text = (
        "<b>অ্যাডভান্সড সেটিংস মোড 📳\n\n"
        "এখান থেকে আপনি কাস্টম ক্যাপশনের মান কাস্টমাইজ করতে পারবেন ✅\n"
        "নিচে থেকে বেছে নিন 👇\n\n"
        f"📂 কাস্টম ক্যাপশন : {caption_text}</b>"
    )
    try:
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^removelog'))
async def remove_log(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await delete_group_setting(int(grp_id), 'log')
    await query.answer("লগ চ্যানেল সরানো হয়েছে!", show_alert=True)
    query.data = f'log_setgs#{grp_id}'
    await handle_log_channel_menu(client, query)

@Client.on_callback_query(filters.regex(r'^set_fsub_ui'))
async def set_fsub_ui(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await query.answer()

    m = await query.message.reply("<b>FSub চ্যানেল হিসেবে সেট করতে চ্যানেল আইডি পাঠান (উদাহরণ: -100xxxxxxx) অথবা <code>/cancel</code></b>")

    try:
        msg = await client.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
        if not msg.text:
            await m.delete()
            await query.message.reply("<b>⚠️ ত্রুটি: অনুগ্রহ করে শুধু লেখা পাঠান।</b>")
            return
        if msg.text == "/cancel":
            await m.delete()
            await handle_forcesub_menu(client, query)
            return

        try:
            channel_id = int(msg.text)
        except ValueError:
             await m.delete()
             await query.message.reply('<b>নিশ্চিত করুন আইডিটি একটি পূর্ণসংখ্যা।</b>')
             return

        try:
            chat = await client.get_chat(channel_id)
        except Exception:
            await m.delete()
            return await query.message.reply(f"<b><code>{channel_id}</code> বৈধ নয়। নিশ্চিত করুন বটটি সেই চ্যানেলে অ্যাডমিন আছে</b>")

        if chat.type != enums.ChatType.CHANNEL:
            await m.delete()
            return await query.message.reply(f"<b><code>{channel_id}</code> এটি কোনো চ্যানেল নয়।</b>")

        settings = await get_settings(int(grp_id))
        current_fsub = settings.get('fsub', [])
        if not isinstance(current_fsub, list):
             if current_fsub:
                 current_fsub = [current_fsub]
             else:
                 current_fsub = []
        if channel_id not in current_fsub:
            current_fsub.append(channel_id)

        await save_group_settings(int(grp_id), 'fsub', current_fsub)
        await m.delete()
        await msg.delete()

        btn = [[InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'fsub_setgs#{grp_id}')]]
        try:
            await query.message.edit(f"<b>গ্রুপের জন্য ফোর্স সাব চ্যানেল সফলভাবে সেট করা হয়েছে\n\nচ্যানেলের নাম - {chat.title}\nআইডি - <code>{channel_id}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
        except FloodWait as fw:
            await asyncio.sleep(fw.value)
            await query.message.edit(f"<b>গ্রুপের জন্য ফোর্স সাব চ্যানেল সফলভাবে সেট করা হয়েছে\n\nচ্যানেলের নাম - {chat.title}\nআইডি - <code>{channel_id}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
        except MessageNotModified:
            pass
    except Exception as e:
        logger.error(e)
        await query.message.reply(f"ত্রুটি: {e}")

@Client.on_callback_query(filters.regex(r'^remove_fsub_ui'))
async def remove_fsub_ui(client, query):
     _, grp_id = query.data.split("#")
     user_id = query.from_user.id if query.from_user else None
     if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
     await delete_group_setting(int(grp_id), 'fsub')
     await query.answer("ফোর্স সাব সরানো হয়েছে!", show_alert=True)
     query.data = f'fsub_setgs#{grp_id}'
     await handle_forcesub_menu(client, query)

@Client.on_callback_query(filters.regex(r'^changelog'))
async def change_log(client, query):
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await query.answer()
    chat = await client.get_chat(int(grp_id))
    invite_link = await get_invite_link(client, grp_id)
    settings = await get_settings(int(grp_id))
    log_channel_id = settings.get('log')
    log_display = f"<code>{log_channel_id}</code>" if log_channel_id else "সেট করা হয়নি"
    try:
        await query.message.edit(f'<b>📌 লগ চ্যানেলের বিবরণ।\n\nলগ চ্যানেল: {log_display}.</b>')
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f'<b>📌 লগ চ্যানেলের বিবরণ।\n\nলগ চ্যানেল: {log_display}.</b>')
    except MessageNotModified:
        pass

    m = await query.message.reply("<b>নতুন লগ চ্যানেল আইডি পাঠান (উদাহরণ: -100123569303) অথবা প্রক্রিয়াটি বাতিল করতে <code>/cancel</code> ব্যবহার করুন</b>")
    while True:
        log_msg = await client.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
        if not log_msg.text:
            await query.message.reply("<b>⚠️ শুধু লেখা! অনুগ্রহ করে একটি চ্যানেল আইডি পাঠান।</b>")
            continue
        if log_msg.text == "/cancel":
            await m.delete()
            await handle_log_channel_menu(client, query)
            return
        if log_msg.text.startswith("-100") and log_msg.text[4:].isdigit() and len(log_msg.text) >= 10:
            try:
                int(log_msg.text)
                break
            except ValueError:
                await query.message.reply("<b>অবৈধ চ্যানেল আইডি! -100 দিয়ে শুরু হওয়া একটি সংখ্যা হতে হবে (উদাহরণ: -100123456789)</b>")
        else:
            await query.message.reply("<b>অবৈধ চ্যানেল আইডি! -100 দিয়ে শুরু হওয়া একটি সংখ্যা হতে হবে (উদাহরণ: -100123456789)</b>")
    try:
        await m.delete()
        await log_msg.delete()
    except Exception:
        pass
    await save_group_settings(int(grp_id), 'log', int(log_msg.text))
    try: 
        await safe_channel_send(client, LOG_CHANNEL, f"#Set_Log_Channel\n\nগ্রুপের নাম : {chat.title}\n\nগ্রুপ আইডি: {grp_id}\nআমন্ত্রণ লিংক : {invite_link}\n\nআপডেট করেছেন : {query.from_user.username or query.from_user.mention}")
    except Exception as e:
        logger.error(e)
    btn = [
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'log_setgs#{grp_id}')]
    ]
    try:
        await query.message.edit(f"<b>লগ চ্যানেলের মান সফলভাবে আপডেট করা হয়েছে ✅\nলগ চ্যানেল: <code>{log_msg.text}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>লগ চ্যানেলের মান সফলভাবে আপডেট করা হয়েছে ✅\nলগ চ্যানেল: <code>{log_msg.text}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^removecaption'))
async def remove_caption(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await delete_group_setting(int(grp_id), 'caption')
    await query.answer("ক্যাপশন সরানো হয়েছে!", show_alert=True)
    query.data = f'caption_setgs#{grp_id}'
    await handle_custom_caption_menu(client, query)

@Client.on_callback_query(filters.regex(r'^changecaption'))
async def change_caption(client, query):
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await query.answer()
    chat = await client.get_chat(int(grp_id))
    invite_link = await get_invite_link(client, grp_id)
    title = chat.title
    settings = await get_settings(int(grp_id))
    current_caption = settings.get('caption')
    caption_text = f"<code>{current_caption}</code>" if current_caption else "সেট করা হয়নি"

    try:
        await query.message.edit(f'<b>📌 কাস্টম ক্যাপশনের বিবরণ।\n\nকাস্টম ক্যাপশন: {caption_text}.</b>')
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f'<b>📌 কাস্টম ক্যাপশনের বিবরণ।\n\nকাস্টম ক্যাপশন: {caption_text}.</b>')
    except MessageNotModified:
        pass

    m = await query.message.reply("<b>নতুন কাস্টম ক্যাপশন পাঠান\n\nক্যাপশনের ফরম্যাট:\nফাইলের নাম -<code>{file_name}</code>\nফাইলের ক্যাপশন - <code>{file_caption}</code>\n<code>ফাইলের আকার - {file_size}</code>\n\nঅথবা প্রক্রিয়াটি বাতিল করতে <code>/cancel</code> ব্যবহার করুন</b>")
    caption_msg = await client.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
    if not caption_msg.text:
        await m.delete()
        await query.message.reply("<b>⚠️ শুধু লেখা! অনুগ্রহ করে একটি লেখা বার্তা পাঠান।</b>")
        return
    if caption_msg.text == "/cancel":
        await m.delete()
        await handle_custom_caption_menu(client, query)
        return
    await m.delete()
    await caption_msg.delete()
    await save_group_settings(int(grp_id), 'caption', caption_msg.text)
    try: 
        await safe_channel_send(client, LOG_CHANNEL, f"#Set_Caption\n\nগ্রুপের নাম : {title}\n\nগ্রুপ আইডি: {grp_id}\nআমন্ত্রণ লিংক : {invite_link}\n\nআপডেট করেছেন : {query.from_user.username or query.from_user.mention}")
    except Exception as e:
        logger.error(e)
    btn = [
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'caption_setgs#{grp_id}')]
    ]
    try:
        await query.message.edit(f"<b>কাস্টম ক্যাপশনের মান সফলভাবে আপডেট করা হয়েছে ✅\n\nকাস্টম ক্যাপশন: <code>{caption_msg.text}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>কাস্টম ক্যাপশনের মান সফলভাবে আপডেট করা হয়েছে ✅\n\nকাস্টম ক্যাপশন: <code>{caption_msg.text}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^toggleverify'))
async def toggle_verify(client, query):
    _, set_type, status, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    new_status = not (status == "True")
    await save_group_settings(int(grp_id), set_type, new_status)
    await query.answer("যাচাইকরণের অবস্থা পরিবর্তন করা হয়েছে ✅")

    # Reload verification settings menu
    await handle_verification_menu(client, query)

@Client.on_callback_query(filters.regex(r'^changeshortner'))
async def change_shortener(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    btn = [
        [InlineKeyboardButton('শর্টনার 1', callback_data=f'shortner_menu#1#{grp_id}')],
        [InlineKeyboardButton('শর্টনার 2', callback_data=f'shortner_menu#2#{grp_id}')],
        [InlineKeyboardButton('শর্টনার 3', callback_data=f'shortner_menu#3#{grp_id}')],
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'verification_setgs#{grp_id}')]
    ]
    try:
        await query.message.edit("<b>পরিচালনার জন্য শর্টনার বেছে নিন:</b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit("<b>পরিচালনার জন্য শর্টনার বেছে নিন:</b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^shortner_menu'))
async def shortener_menu_handler(client, query):
    _, num, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    settings = await get_settings(int(grp_id))
    suffix = "" if num == "1" else f"_{'two' if num == '2' else 'three'}"
    current_url = settings.get(f'shortner{suffix}')
    current_api = settings.get(f'api{suffix}')
    if current_api:
        current_api = f"{str(current_api)[:4]}••••" if len(str(current_api)) > 4 else "সেট করা আছে"

    text = f"<b>শর্টনার {num} সেটিংস:</b>\n\n🌐 ডোমেইন: {current_url or 'সেট করা হয়নি'}\n🔗 API: {current_api or 'সেট করা হয়নি'}"

    set_text = "সেট করুন"

    btn = [
        [InlineKeyboardButton(set_text, callback_data=f'set_verify{num}#{grp_id}')],
        [InlineKeyboardButton('সরান', callback_data=f'rm_verify{num}#{grp_id}')],
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'changeshortner#{grp_id}')]
    ]
    try:
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(text, reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^rm_verify'))
async def remove_shortener(client, query):
    shortner_num = query.data.split("#")[0][-1]
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    suffix = "" if shortner_num == "1" else f"_{'two' if shortner_num == '2' else 'three'}"
    await delete_group_setting(int(grp_id), f'shortner{suffix}')
    await delete_group_setting(int(grp_id), f'api{suffix}')
    await query.answer(f"শর্টনার {shortner_num} সরানো হয়েছে!", show_alert=True)
    query.data = f'shortner_menu#{shortner_num}#{grp_id}'
    await shortener_menu_handler(client, query)

@Client.on_callback_query(filters.regex(r'^set_verify'))
async def set_shortener(client, query):
    shortner_num = query.data.split("#")[0][-1]
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await query.answer()
    settings = await get_settings(int(grp_id))
    suffix = "" if shortner_num == "1" else f"_{'two' if shortner_num == '2' else 'three'}"
    current_url = settings.get(f'shortner{suffix}', "আপনি কোনো মান সেট করেননি, তাই ডিফল্ট মান ব্যবহার করা হচ্ছে")
    current_api = settings.get(f'api{suffix}', "আপনি কোনো মান সেট করেননি, তাই ডিফল্ট মান ব্যবহার করা হচ্ছে")
    if current_api and not current_api.startswith("আপনি"):
        current_api = f"{current_api[:4]}••••" if len(current_api) > 4 else "সেট করা আছে"

    # Set query.data for back handling
    query.data = f'shortner_menu#{shortner_num}#{grp_id}'

    try:
        await query.message.edit(f"<b>📌 শর্টনার {shortner_num}-এর বিবরণ:\n🌐 ওয়েবসাইট: <code>{current_url}</code>\n🔗 API: <code>{current_api}</code></b>")
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>📌 শর্টনার {shortner_num}-এর বিবরণ:\n🌐 ওয়েবসাইট: <code>{current_url}</code>\n🔗 API: <code>{current_api}</code></b>")
    except MessageNotModified:
        pass

    m = await query.message.reply("<b>নতুন শর্টনার ওয়েবসাইট পাঠান (http:// অথবা https:// দিয়ে শুরু হতে হবে) অথবা প্রক্রিয়াটি বাতিল করতে <code>/cancel</code> ব্যবহার করুন</b>")
    while True:
        url_msg = await client.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
        if not url_msg.text:
            await query.message.reply("<b>⚠️ শুধু লেখা! অনুগ্রহ করে একটি URL পাঠান।</b>")
            continue
        if url_msg.text == "/cancel":
            await m.delete()
            await shortener_menu_handler(client, query)
            return
        if not (url_msg.text.startswith("http://") or url_msg.text.startswith("https://")):
            await query.message.reply("<b>⚠️ অবৈধ URL! http:// অথবা https:// দিয়ে শুরু করুন।</b>")
            continue
        break
    await m.delete()
    await url_msg.delete()
    n = await query.message.reply("<b>এখন শর্টনার API পাঠান অথবা প্রক্রিয়াটি বাতিল করতে <code>/cancel</code> ব্যবহার করুন</b>")
    while True:
        key_msg = await client.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
        if not key_msg.text:
            await query.message.reply("<b>⚠️ শুধু লেখা! অনুগ্রহ করে একটি API কী পাঠান।</b>")
            continue
        if key_msg.text == "/cancel":
            await n.delete()
            await shortener_menu_handler(client, query)
            return
        break
    await n.delete()
    await key_msg.delete()
    await save_group_settings(int(grp_id), f'shortner{suffix}', url_msg.text)
    await save_group_settings(int(grp_id), f'api{suffix}', key_msg.text)
    masked_key = f"{key_msg.text[:4]}••••" if len(key_msg.text) > 4 else "সেট করা আছে"
    invite_link = await get_invite_link(client, grp_id)
    log_message = f"#New_Shortner_Set\n\n শর্টনার নম্বর - {shortner_num}\nগ্রুপ লিংক - `{invite_link}`\n\nগ্রুপ আইডি : `{grp_id}`\nযোগ করেছেন - `{user_id}`\nশর্টনার সাইট - {url_msg.text}\nশর্টনার API - `{masked_key}`"
    try: 
        await safe_channel_send(client, LOG_CHANNEL, log_message, link_preview_options=LinkPreviewOptions(is_disabled=True))
    except Exception as e:
        logger.error(e)

    btn = [
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'shortner_menu#{shortner_num}#{grp_id}')]
    ]
    try:
        await query.message.edit(f"<b>শর্টনার {shortner_num}-এর মান সফলভাবে আপডেট করা হয়েছে ✅\n\nওয়েবসাইট: <code>{url_msg.text}</code>\nAPI: <code>{masked_key}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>শর্টনার {shortner_num}-এর মান সফলভাবে আপডেট করা হয়েছে ✅\n\nওয়েবসাইট: <code>{url_msg.text}</code>\nAPI: <code>{masked_key}</code></b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^changetime'))
async def change_time(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    btn = [
        [InlineKeyboardButton('সময় 1', callback_data=f'time_menu#1#{grp_id}')],
        [InlineKeyboardButton('সময় 2', callback_data=f'time_menu#2#{grp_id}')],
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'verification_setgs#{grp_id}')]
    ]
    try:
        await query.message.edit("<b>পরিচালনার জন্য যাচাইকরণের সময় বেছে নিন:</b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit("<b>পরিচালনার জন্য যাচাইকরণের সময় বেছে নিন:</b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^time_menu'))
async def time_menu_handler(client, query):
    _, num, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    settings = await get_settings(int(grp_id))
    # Mapping: 1->verify_time (old 2nd), 2->third_verify_time (old 3rd)
    if num == "1":
        key = "verify_time"
    elif num == "2":
        key = "third_verify_time"
    else:
        return await query.answer("অবৈধ সময় নির্বাচন")

    val = settings.get(key)
    set_text = "সেট করুন"

    btn = [
        [InlineKeyboardButton(set_text, callback_data=f'set_time{num}#{grp_id}')],
        [InlineKeyboardButton('সরান', callback_data=f'rm_time{num}#{grp_id}')],
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'changetime#{grp_id}')]
    ]
    try:
        await query.message.edit(f"<b>⏰ সময় {num} সেটিংস:</b>\n\n⏱️ মান: {val or 'সেট করা হয়নি'}", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>⏰ সময় {num} সেটিংস:</b>\n\n⏱️ মান: {val or 'সেট করা হয়নি'}", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^rm_time'))
async def remove_time(client, query):
    time_num = query.data.split("#")[0][-1]
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    if time_num == "1":
        key = "verify_time"
    elif time_num == "2":
        key = "third_verify_time"
    else:
        return await query.answer("অবৈধ সময় নির্বাচন")

    await delete_group_setting(int(grp_id), key)
    await query.answer(f"সময় {time_num} সরানো হয়েছে!", show_alert=True)

    query.data = f'time_menu#{time_num}#{grp_id}'
    await time_menu_handler(client, query)

@Client.on_callback_query(filters.regex(r'^set_time'))
async def set_time(client, query):
    time_num = query.data.split("#")[0][-1]
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await query.answer()

    settings = await get_settings(int(grp_id))
    if time_num == "1":
        key = "verify_time"
    elif time_num == "2":
        key = "third_verify_time"
    else:
        return await query.answer("অবৈধ সময় নির্বাচন")

    current_time = settings.get(key, 'সেট করা হয়নি')
    query.data = f'time_menu#{time_num}#{grp_id}'

    try:
        await query.message.edit(f"<b>📌 {time_num} নম্বর যাচাইকরণের সময়ের বিবরণ:\n\n⏱️ যাচাইকরণের সময়: {current_time}</b>")
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>📌 {time_num} নম্বর যাচাইকরণের সময়ের বিবরণ:\n\n⏱️ যাচাইকরণের সময়: {current_time}</b>")
    except MessageNotModified:
        pass

    m = await query.message.reply("<b>নতুন যাচাইকরণের সময় পাঠান (সেকেন্ডে) অথবা প্রক্রিয়াটি বাতিল করতে <code>/cancel</code> ব্যবহার করুন।</b>")
    while True:
        time_msg = await client.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
        if not time_msg.text:
            await query.message.reply("<b>⚠️ শুধু লেখা! অনুগ্রহ করে একটি সংখ্যা পাঠান।</b>")
            continue
        if time_msg.text == "/cancel":
            await m.delete()
            await time_menu_handler(client, query)
            return
        if time_msg.text.isdigit() and int(time_msg.text) > 0:
            break
        else:
            await query.message.reply("<b>অবৈধ সময়! একটি ধনাত্মক সংখ্যা হতে হবে (উদাহরণ: 60)</b>")
    await m.delete()
    await time_msg.delete()
    await save_group_settings(int(grp_id), key, int(time_msg.text))
    invite_link = await get_invite_link(client, grp_id)
    log_message = f"#New_Time_Set\n\n সময় নম্বর - {time_num}\nগ্রুপ লিংক - `{invite_link}`\n\nগ্রুপ আইডি : `{grp_id}`\nযোগ করেছেন - `{user_id}`\nসময় - {time_msg.text}"
    try:
        await safe_channel_send(client, LOG_CHANNEL, log_message, link_preview_options=LinkPreviewOptions(is_disabled=True))
    except Exception as e:
        logger.error(e)

    btn = [
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'time_menu#{time_num}#{grp_id}')]
    ]
    try:
        await query.message.edit(f"<b>{time_num} নম্বর যাচাইকরণের সময় সফলভাবে আপডেট করা হয়েছে ✅\n\nযাচাইকরণের সময়: {time_msg.text}</b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>{time_num} নম্বর যাচাইকরণের সময় সফলভাবে আপডেট করা হয়েছে ✅\n\nযাচাইকরণের সময়: {time_msg.text}</b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^changetutorial'))
async def change_tutorial(client, query):
    _, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    btn = [
        [InlineKeyboardButton('টিউটোরিয়াল 1', callback_data=f'tutorial_menu#1#{grp_id}')],
        [InlineKeyboardButton('টিউটোরিয়াল 2', callback_data=f'tutorial_menu#2#{grp_id}')],
        [InlineKeyboardButton('টিউটোরিয়াল 3', callback_data=f'tutorial_menu#3#{grp_id}')],
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'verification_setgs#{grp_id}')]
    ]
    try:
        await query.message.edit("<b>পরিচালনার জন্য টিউটোরিয়াল বেছে নিন:</b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit("<b>পরিচালনার জন্য টিউটোরিয়াল বেছে নিন:</b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^tutorial_menu'))
async def tutorial_menu_handler(client, query):
    _, num, grp_id = query.data.split("#")
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    settings = await get_settings(int(grp_id))
    suffix = "" if num == "1" else f"_{'2' if num == '2' else '3'}"
    val = settings.get(f'tutorial{suffix}')
    set_text = "সেট করুন"

    btn = [
        [InlineKeyboardButton(set_text, callback_data=f'set_tutorial{num}#{grp_id}')],
        [InlineKeyboardButton('সরান', callback_data=f'rm_tutorial{num}#{grp_id}')],
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'changetutorial#{grp_id}')]
    ]
    try:
        await query.message.edit(f"<b>📹 টিউটোরিয়াল {num} সেটিংস:</b>\n\n🔗 মান: {val or 'সেট করা হয়নি'}", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>📹 টিউটোরিয়াল {num} সেটিংস:</b>\n\n🔗 মান: {val or 'সেট করা হয়নি'}", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r'^rm_tutorial'))
async def remove_tutorial(client, query):
    tutorial_num = query.data.split("#")[0][-1]
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)

    suffix = "" if tutorial_num == "1" else f"_{'2' if tutorial_num == '2' else '3'}"
    await delete_group_setting(int(grp_id), f'tutorial{suffix}')
    await query.answer(f"টিউটোরিয়াল {tutorial_num} সরানো হয়েছে!", show_alert=True)
    query.data = f'tutorial_menu#{tutorial_num}#{grp_id}'
    await tutorial_menu_handler(client, query)

@Client.on_callback_query(filters.regex(r'^set_tutorial'))
async def set_tutorial(client, query):
    tutorial_num = query.data.split("#")[0][-1]
    grp_id = query.data.split("#")[1]
    user_id = query.from_user.id if query.from_user else None
    if not await is_check_admin(client, int(grp_id), user_id):
        return await query.answer("এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.", show_alert=True)
    await query.answer()
    settings = await get_settings(int(grp_id))
    suffix = "" if tutorial_num == "1" else f"_{'2' if tutorial_num == '2' else '3'}"
    tutorial_url = settings.get(f'tutorial{suffix}', "আপনি কোনো মান সেট করেননি, তাই ডিফল্ট মান ব্যবহার করা হচ্ছে")
    query.data = f'tutorial_menu#{tutorial_num}#{grp_id}'

    try:
        await query.message.edit(f"<b>📌 টিউটোরিয়াল {tutorial_num}-এর বিবরণ:\n\n🔗 টিউটোরিয়াল URL: {tutorial_url}.</b>")
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>📌 টিউটোরিয়াল {tutorial_num}-এর বিবরণ:\n\n🔗 টিউটোরিয়াল URL: {tutorial_url}.</b>")
    except MessageNotModified:
        pass

    m = await query.message.reply("<b>নতুন টিউটোরিয়াল URL পাঠান (http:// অথবা https:// দিয়ে শুরু হতে হবে) অথবা প্রক্রিয়াটি বাতিল করতে <code>/cancel</code> ব্যবহার করুন</b>")
    while True:
        tutorial_msg = await client.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
        if not tutorial_msg.text:
            await query.message.reply("<b>⚠️ শুধু লেখা! অনুগ্রহ করে একটি URL পাঠান।</b>")
            continue
        if tutorial_msg.text == "/cancel":
            await m.delete()
            await tutorial_menu_handler(client, query)
            return
        if not (tutorial_msg.text.startswith("http://") or tutorial_msg.text.startswith("https://")):
            await query.message.reply("<b>⚠️ অবৈধ URL! http:// অথবা https:// দিয়ে শুরু করুন।</b>")
            continue
        break
    await m.delete()
    await tutorial_msg.delete()
    await save_group_settings(int(grp_id), f'tutorial{suffix}', tutorial_msg.text)
    invite_link = await get_invite_link(client, grp_id)
    log_message = f"#New_Tutorial_Set\n\n টিউটোরিয়াল নম্বর - {tutorial_num}\nগ্রুপ লিংক - `{invite_link}`\n\nগ্রুপ আইডি : `{grp_id}`\nযোগ করেছেন - `{user_id}`\nটিউটোরিয়াল - {tutorial_msg.text}"
    try:
        await safe_channel_send(client, LOG_CHANNEL, log_message, link_preview_options=LinkPreviewOptions(is_disabled=True))
    except Exception as e:
        logger.error(e)

    btn = [
        [InlineKeyboardButton('⇋ ফিরে যান ⇋', callback_data=f'tutorial_menu#{tutorial_num}#{grp_id}')]
    ]
    try:
        await query.message.edit(f"<b>টিউটোরিয়াল {tutorial_num}-এর মান সফলভাবে আপডেট করা হয়েছে ✅\n\nটিউটোরিয়াল URL: {tutorial_msg.text}</b>", reply_markup=InlineKeyboardMarkup(btn))
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
        await query.message.edit(f"<b>টিউটোরিয়াল {tutorial_num}-এর মান সফলভাবে আপডেট করা হয়েছে ✅\n\nটিউটোরিয়াল URL: {tutorial_msg.text}</b>", reply_markup=InlineKeyboardMarkup(btn))
    except MessageNotModified:
        pass

@Client.on_callback_query(filters.regex(r"^delete_group_check"))
async def prompt_group_deletion(client, query):
    try:
        _, grp_id = query.data.split("#")
        userid = query.from_user.id
        if not await is_check_admin(client, int(grp_id), userid):
            await query.answer("<b>এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.</b>", show_alert=True)
            return

        buttons = [
            [
                InlineKeyboardButton('হ্যাঁ, মুছে ফেলুন', callback_data=f'delete_group#{grp_id}', style=enums.ButtonStyle.DANGER),  
                InlineKeyboardButton('বাতিল', callback_data=f'grp_pm#{grp_id}')
            ]
        ]
        await query.message.edit_text(
            "<b>⚠️ আপনি কি নিশ্চিত যে এই গ্রুপটি ডাটাবেস থেকে মুছে ফেলতে চান? বটটিও গ্রুপটি ছেড়ে চলে যাবে।</b>",
            reply_markup=InlineKeyboardMarkup(buttons),
            parse_mode=enums.ParseMode.HTML
        )
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
    except Exception as e:
        logger.error(f"Callback Error - {e}")
        await query.answer("একটি ত্রুটি ঘটেছে!", show_alert=True)

@Client.on_callback_query(filters.regex(r"^delete_group#"))
async def process_group_deletion(client, query):
    try:
        try:
            _, grp_id = query.data.split("#")
        except ValueError:
            return
        userid = query.from_user.id
        if not await is_check_admin(client, int(grp_id), userid):
            await query.answer("<b>এটি ব্যবহার করতে আপনাকে অ্যাডমিন হতে হবে ✅.</b>", show_alert=True)
            return
        await db.delete_chat(int(grp_id))
        await query.answer("গ্রুপ সফলভাবে মুছে ফেলা হয়েছে ✅", show_alert=True)
        await query.message.edit_text("<b>✅ গ্রুপটি ডাটাবেস থেকে মুছে ফেলা হয়েছে এবং বট গ্রুপটি ছেড়ে চলে গেছে।</b>")
        try:
            await client.leave_chat(int(grp_id))
        except Exception as e:
            logger.error(f"Error leaving group {grp_id}: {e}")
    except FloodWait as fw:
        await asyncio.sleep(fw.value)
    except Exception as e:
        logger.error(f"Callback Error - {e}")
        await query.answer("একটি ত্রুটি ঘটেছে!", show_alert=True)

