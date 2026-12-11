import os
import re
import logging
import random
import asyncio
import string
import sys
from .pmfilter import auto_filter 
from Script import script
from datetime import datetime, timedelta
from database.refer import referdb
from database.config_db import mdb
from pyrogram.types import LinkPreviewOptions, InlineKeyboardButton, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup, CopyTextButton
from pyrogram import Client, filters, enums, StopPropagation
from pyrogram.errors import FloodWait, MediaEmpty, UserNotParticipant, ChannelInvalid, PeerIdInvalid, UserIsBlocked, InputUserDeactivated
from database.ia_filterdb import Media, Media2, get_file_details, unpack_new_file_id, get_bad_files, save_file, delete_file_from_db
from database.users_chats_db import db
from info import (
    LOG_CHANNEL, IMDB_TEMPLATE, IS_VERIFY, TUTORIAL, TUTORIAL_2, TUTORIAL_3, EMOJI_MODE, REACTIONS,
    VERIFY_IMG, TWO_VERIFY_GAP, UPDATE_CHNL_LNK, PICS, PICS_URL, ADMINS, SUBSCRIPTION, OWNER_LNK , 
    OWNER_UPI_ID, QR_CODE, AUTH_CHANNELS, AUTH_REQ_CHANNELS, FSUB_PICS, THREE_VERIFY_GAP, CUSTOM_FILE_CAPTION,
    COVERX, PROTECT_CONTENT, DELETE_TIME, PREMIUM_STREAM_MODE, STREAM_MODE, SUPPORT_CHAT_ID, REQST_CHANNEL,
    LOG_CHANNEL, SHORTENER_API, SHORTENER_API2, SHORTENER_API3, SHORTENER_WEBSITE, SHORTENER_WEBSITE2, SHORTENER_WEBSITE3,
    TZ
)
from utils import get_settings, save_group_settings, is_subscribed, is_req_subscribed, get_size, get_shortlink, is_check_admin, temp, get_readable_time, get_time, generate_settings_text, clean_filename, get_random_mix_id

logger = logging.getLogger(__name__)

BATCH_FILES = {}
REQUEST_INVITE_LINK_CACHE: dict[int, str] = {}


@Client.on_message(filters.command("start") & filters.incoming)
async def start(client, message):
    try:
        if EMOJI_MODE:
            try:
                asyncio.create_task(message.react(emoji=random.choice(REACTIONS), big=True))
            except Exception:
                asyncio.create_task(message.react(emoji="⚡️"))
                pass
        m = message
        if len(m.command) == 2 and m.command[1].startswith(('notcopy', 'sendall')):
            _, userid, verify_id, file_id = m.command[1].split("_", 3)
            user_id = int(userid)
            grp_id = temp.VERIFICATIONS.get(user_id, 0)
            settings = await get_settings(grp_id)         
            verify_id_info = await db.get_verify_id_info(user_id, verify_id)
            if not verify_id_info or verify_id_info["verified"]:
                return await message.reply(script.LINK_EXPIRED_TXT)  

            if await db.user_verified(user_id):
                key = "third_time_verified"
            else:
                key = "second_time_verified" if await db.is_user_verified(user_id) else "last_verified"
            current_time = datetime.now(tz=TZ)
            await db.update_notcopy_user(user_id, {key:current_time})
            await db.update_verify_id_info(user_id, verify_id, {"verified":True})
            if key == "third_time_verified": 
                num = 3 
            else: 
                num =  2 if key == "second_time_verified" else 1 
            if key == "third_time_verified": 
                msg = script.THIRDT_VERIFY_COMPLETE_TEXT
            else:
                msg = script.SECOND_VERIFY_COMPLETE_TEXT if key == "second_time_verified" else script.VERIFY_COMPLETE_TEXT
            if message.command[1].startswith('sendall'):
                verifiedfiles = f"https://telegram.me/{temp.U_NAME}?start=allfiles_{grp_id}_{file_id}"
            else:
                verifiedfiles = f"https://telegram.me/{temp.U_NAME}?start=file_{grp_id}_{file_id}"
            await client.send_message(settings['log'], script.VERIFIED_LOG_TEXT.format(m.from_user.mention, user_id, datetime.now(TZ).strftime('%d %B %Y'), num))
            btn = [[
                InlineKeyboardButton("✅ ফাইল পেতে এখানে ক্লিক করুন ✅", url=verifiedfiles),
            ]]
            reply_markup = InlineKeyboardMarkup(btn)
            dlt=await m.reply_photo(
                photo=(VERIFY_IMG),
                caption=msg.format(message.from_user.mention, get_readable_time(TWO_VERIFY_GAP)),
                reply_markup=reply_markup,
                parse_mode=enums.ParseMode.HTML
            )

            await asyncio.sleep(300)
            await dlt.delete()
            return         
        if message.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
            buttons = [[
                        InlineKeyboardButton('👑 প্রিমিয়াম সাবস্ক্রিপশন কিনুন 👑', url='https://t.me/Movixuniverse_search_bot?start=premium')
                    ],[
                        InlineKeyboardButton('🍁 আপডেট চ্যানেল 🍁', url=UPDATE_CHNL_LNK)
                      ]]
            reply_markup = InlineKeyboardMarkup(buttons)
            await message.reply(script.GSTART_TXT.format(message.from_user.mention if message.from_user else message.chat.title, temp.U_NAME, temp.B_NAME), reply_markup=reply_markup, link_preview_options=LinkPreviewOptions(is_disabled=True))

            await asyncio.sleep(2) 
            if not await db.get_chat(message.chat.id):
                total=await client.get_chat_members_count(message.chat.id)
                await client.send_message(LOG_CHANNEL, script.LOG_TEXT_G.format(message.chat.title, message.chat.id, total, "Unknown"))       
                await db.add_chat(message.chat.id, message.chat.title)
            return 
        if not await db.is_user_exist(message.from_user.id):
            await db.add_user(message.from_user.id, message.from_user.first_name)
            await client.send_message(LOG_CHANNEL, script.LOG_TEXT_P.format(message.from_user.id, message.from_user.mention))
        if len(message.command) != 2:
            buttons = [[
                        InlineKeyboardButton('👑 প্রিমিয়াম সাবস্ক্রিপশন কিনুন 👑', url='https://t.me/Movixuniverse_search_bot?start=premium')
                    ],[
                        InlineKeyboardButton(' সাহায্য 📢', callback_data='help'),
                        InlineKeyboardButton(' সম্পর্কে 📖', callback_data='about')
                    ],[
                        InlineKeyboardButton('রেফার করুন 🤝', callback_data="reffff"),
                        InlineKeyboardButton('আপগ্রেড 🎟', callback_data="premium_info"),
                    ]]
            reply_markup = InlineKeyboardMarkup(buttons)
            current_time = datetime.now(TZ)
            curr_time = current_time.hour        
            if curr_time < 12:
                gtxt = "শুভ সকাল 🌞" 
            elif curr_time < 17:
                gtxt = "শুভ দুপুর 🌓" 
            elif curr_time < 21:
                gtxt = "শুভ সন্ধ্যা 🌘"
            else:
                gtxt = "শুভ রাত্রি 🌑"
            if len(PICS) == 1:
                PIC = PICS[0]
            else:
                try:      
                    PIC = f"{random.choice(PICS_URL)}?r={get_random_mix_id()}"
                except Exception:
                    PIC = random.choice(PICS)
            try:
                await message.reply_photo(
                    photo=PIC,
                    caption=script.START_TXT.format(message.from_user.mention, gtxt, temp.U_NAME, temp.B_NAME),
                    reply_markup=reply_markup,
                    parse_mode=enums.ParseMode.HTML
                )
            except Exception:
                await message.reply_text(
                    text=script.START_TXT.format(message.from_user.mention, gtxt, temp.U_NAME, temp.B_NAME),
                    reply_markup=reply_markup,
                    parse_mode=enums.ParseMode.HTML
                )
            return

        if len(message.command) == 2 and message.command[1] in ["subscribe", "error", "okay", "help"]:
            buttons = [[
                        InlineKeyboardButton('👑 প্রিমিয়াম সাবস্ক্রিপশন কিনুন 👑', url='https://t.me/Movixuniverse_search_bot?start=premium')
                    ],[
                        InlineKeyboardButton(' সাহায্য 📢', callback_data='help'),
                        InlineKeyboardButton(' সম্পর্কে 📖', callback_data='about')
                    ],[
                        InlineKeyboardButton('রেফার করুন 🤝', callback_data="reffff"),
                        InlineKeyboardButton('আপগ্রেড 🎟', callback_data="premium_info"),
                    ]]
            reply_markup = InlineKeyboardMarkup(buttons)
            current_time = datetime.now(TZ)
            curr_time = current_time.hour        
            if curr_time < 12:
                gtxt = "শুভ সকাল 🌞" 
            elif curr_time < 17:
                gtxt = "শুভ দুপুর 🌓" 
            elif curr_time < 21:
                gtxt = "শুভ সন্ধ্যা 🌘"
            else:
                gtxt = "শুভ রাত্রি 🌑"
            if len(PICS) == 1:
                PIC = PICS[0]
            else:
                try:
                    PIC = f"{random.choice(PICS_URL)}?r={get_random_mix_id()}"
                except Exception:
                    PIC = random.choice(PICS)
            try:
                await message.reply_photo(
                    photo=PIC,
                    caption=script.START_TXT.format(message.from_user.mention, gtxt, temp.U_NAME, temp.B_NAME),
                    reply_markup=reply_markup,
                    parse_mode=enums.ParseMode.HTML
                )
            except Exception:
                await message.reply_text(
                    text=script.START_TXT.format(message.from_user.mention, gtxt, temp.U_NAME, temp.B_NAME),
                    reply_markup=reply_markup,
                    parse_mode=enums.ParseMode.HTML
                )
            return
        if message.command[1].startswith("reff_"):
            try:
                user_id = int(message.command[1].split("_")[1])
            except ValueError:
                await message.reply_text("<b>‼️ অবৈধ রেফার!</b>")
                return
            if user_id == message.from_user.id:
                await message.reply_text(script.REFER_SELF_ALRT)
                return
            if await referdb.is_user_in_list(message.from_user.id):
                await message.reply_text(script.REFER_ALREADY_ALRT)
                return
            if await db.is_user_exist(message.from_user.id): 
                await message.reply_text(script.REFER_ALREADY_JOINED_ALRT)
                return 
            try:
                uss = await client.get_users(user_id)
            except Exception:
                return 	    
            await referdb.add_user(message.from_user.id)
            fromuse = await referdb.get_refer_points(user_id) + 10
            if fromuse >= 100:
                await referdb.add_refer_points(user_id, 0) 
                await message.reply_text(script.REFER_INVITED_ALRT.format(uss.mention))		    
                await client.send_message(chat_id=user_id, text=script.REFER_CONGRATS_ALRT.format(message.from_user.mention)) 	
                seconds = 2592000
                if seconds > 0:
                    await db.extend_premium(user_id, seconds)		    
                    await client.send_message(
                        chat_id=user_id,
                        text=f"<b>হ্যালো {uss.mention}\n\nআপনি 10 জন ব্যবহারকারীকে আমন্ত্রণ জানিয়ে 1 মাসের প্রিমিয়াম সাবস্ক্রিপশন পেয়েছেন ❗</b>",
                        link_preview_options=LinkPreviewOptions(is_disabled=True)              
                    )
                for admin in ADMINS:
                    await client.send_message(chat_id=admin, text=f"এই ব্যবহারকারী সফলভাবে কাজটি সম্পন্ন করেছেন:\n\nব্যবহারকারীর নাম: {uss.mention}\n\nব্যবহারকারীর আইডি: {uss.id}!")	
            else:
                await referdb.add_refer_points(user_id, fromuse)
                await message.reply_text(script.REFER_INVITED_ALRT.format(uss.mention))
                await client.send_message(user_id, script.REFER_CONGRATS_ALRT.format(message.from_user.mention))
            return

        if len(message.command) == 2 and message.command[1] in ["premium"]:
            buttons = [[
                        InlineKeyboardButton('📲 পেমেন্টের স্ক্রিনশট পাঠান', url=OWNER_LNK)
                      ],[
                        InlineKeyboardButton('বিকাশ/নগদ নাম্বার কপি করুন 📋', copy_text=CopyTextButton(text=OWNER_UPI_ID), style=enums.ButtonStyle.PRIMARY)
                      ],[
                        InlineKeyboardButton('❌ বন্ধ করুন ❌', callback_data='close_data', style=enums.ButtonStyle.DANGER)
                      ]]
            reply_markup = InlineKeyboardMarkup(buttons)
            await message.reply_photo(
                photo=(SUBSCRIPTION),
                caption=script.PREPLANS_TXT.format(message.from_user.mention, OWNER_UPI_ID, QR_CODE),
                reply_markup=reply_markup,
                parse_mode=enums.ParseMode.HTML
            )
            return  

        if len(message.command) == 2 and message.command[1].startswith('getfile'):
            movies = message.command[1].split("-", 1)[1] 
            movie = movies.replace('-',' ')
            message.text = movie 
            await auto_filter(client, message)
            raise StopPropagation

        data = message.command[1]
        try:
            _, grp_id, file_id = data.split("_", 2)
            grp_id = int(grp_id)
        except Exception:
            grp_id = 0
            file_id = data

        # লিংকের file_id-ই ডাটাবেসের কী (Media.file_id) — base64-decode করে
        # কাটা যাবে না: packed বাইটে "_" (0x5f) থাকলে পুরনো কোড ওই পর্যন্ত
        # কেটে ফেলত, ফলে get_file_details ভুল ID খুঁজত আর fallback-ও সেই
        # বিকৃত ID দিয়েই চেষ্টা করত — ব্যবহারকারী ফাইল পেত না।
        decoded_file_id = file_id

        file_details_task = asyncio.create_task(get_file_details(decoded_file_id))
        if not await db.has_premium_access(message.from_user.id): 
            try:
                btn = []
                chat = grp_id
                settings      = await get_settings(chat)
                fsub_channels = list(dict.fromkeys((settings.get('fsub', []) if settings else [])+ AUTH_CHANNELS)) 

                if fsub_channels and AUTH_REQ_CHANNELS:
                    res1, res2 = await asyncio.gather(
                        is_subscribed(client, message.from_user.id, fsub_channels),
                        is_req_subscribed(client, message.from_user.id, AUTH_REQ_CHANNELS)
                    )
                    btn += res1 + res2
                elif fsub_channels:
                    btn += await is_subscribed(client, message.from_user.id, fsub_channels)
                elif AUTH_REQ_CHANNELS:
                    btn += await is_req_subscribed(client, message.from_user.id, AUTH_REQ_CHANNELS)
                if btn:
                    if len(message.command) > 1 and "_" in message.command[1]:
                        kk, file_id = message.command[1].split("_", 1)
                        btn.append([
                            InlineKeyboardButton("♻️ আবার চেষ্টা করুন ♻️", callback_data=f"checksub#{kk}#{file_id}")
                        ])
                    reply_markup = InlineKeyboardMarkup(btn)
                    photo = random.choice(FSUB_PICS) if FSUB_PICS else "https://graph.org/file/7478ff3eac37f4329c3d8.jpg"
                    caption = script.FORCESUB_TXT.format(message.from_user.mention)
                    await message.reply_photo(
                        photo=photo,
                        caption=caption,
                        reply_markup=reply_markup,
                        parse_mode=enums.ParseMode.HTML
                    )
                    return

            except Exception as e:
                logger.error(f"❗️ Force Sub Error:\n\n{repr(e)}")

        user_id = m.from_user.id
        if not await db.has_premium_access(user_id):
            try:
                grp_id = int(grp_id)
                settings = await get_settings(grp_id)
                if settings.get("is_verify", IS_VERIFY):
                    user_verified, is_second_shortener, is_third_shortener = await asyncio.gather(
                        db.is_user_verified(user_id),
                        db.use_second_shortener(user_id, settings.get('verify_time', TWO_VERIFY_GAP)),
                        db.use_third_shortener(user_id, settings.get('third_verify_time', THREE_VERIFY_GAP))
                    )
                    if not user_verified or is_second_shortener or is_third_shortener:
                        verify_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=7))
                        await db.create_verify_id(user_id, verify_id)
                        temp.VERIFICATIONS[user_id] = grp_id
                        if message.command[1].startswith('allfiles'):
                            verify = await get_shortlink(f"https://telegram.me/{temp.U_NAME}?start=sendall_{user_id}_{verify_id}_{file_id}", grp_id, is_second_shortener, is_third_shortener)
                        else:
                            verify = await get_shortlink(f"https://telegram.me/{temp.U_NAME}?start=notcopy_{user_id}_{verify_id}_{file_id}", grp_id, is_second_shortener, is_third_shortener)
                        if is_third_shortener:
                            howtodownload = settings.get('tutorial_3', TUTORIAL_3)
                        else:
                            howtodownload = settings.get('tutorial_2', TUTORIAL_2) if is_second_shortener else settings.get('tutorial', TUTORIAL)
                        buttons = [[
                            InlineKeyboardButton(text="♻️ যাচাই করতে এখানে ক্লিক করুন ♻️", url=verify)
                        ],[
                            InlineKeyboardButton(text="⁉️ কীভাবে যাচাই করবেন ⁉️", url=howtodownload)
                        ]]
                        reply_markup=InlineKeyboardMarkup(buttons)
                        if await db.user_verified(user_id): 
                            msg = script.THIRDT_VERIFICATION_TEXT
                        else:            
                            msg = script.SECOND_VERIFICATION_TEXT if is_second_shortener else script.VERIFICATION_TEXT
                        n=await m.reply_text(
                            text=msg.format(message.from_user.mention),
                            protect_content = True,
                            reply_markup=reply_markup,
                            parse_mode=enums.ParseMode.HTML
                        )
                        await asyncio.sleep(300) 
                        await n.delete()
                        await m.delete()
                        return
            except Exception as e:
                logger.error("Error In Verification: %s", e)
                pass

        files_ = await file_details_task
        if data.startswith("allfiles"):
            try:
                files = temp.GETALL.get(file_id)
                if not files:
                    return await message.reply('<b><i>এমন কোনো ফাইল নেই !</b></i>')
                send_allfiles = []
                cover = None
                for file in files:
                    file_id = file.file_id
                    files_ = await get_file_details(file_id)
                    files1 = files_[0]
                    title = clean_filename(files1.file_name)
                    cover = files1.cover
                    size = get_size(files1.file_size)
                    f_caption = files1.caption
                    settings = await get_settings(int(grp_id))
                    DREAMX_CAPTION = settings.get('caption', CUSTOM_FILE_CAPTION)
                    if DREAMX_CAPTION:
                        try:
                            f_caption=DREAMX_CAPTION.format(file_name= '' if title is None else title, file_size='' if size is None else size, file_caption='' if f_caption is None else f_caption)
                        except Exception as e:
                            logger.warning("Failed to format caption: %s", e)
                            f_caption = clean_filename(files1.file_name)
                    if f_caption is None:
                        f_caption = f"{clean_filename(files1.file_name)}"
                    btn = await stream_buttons(message.from_user.id, file_id)
                    if files1.file_type == 'video':
                        msg = await client.send_video(
                            chat_id=message.from_user.id,
                            video=file_id,
                            caption=f_caption,
                            video_cover=cover,
                            protect_content=settings.get('file_secure', PROTECT_CONTENT),
                            reply_markup=InlineKeyboardMarkup(btn)
                        )
                    else:
                        msg = await client.send_cached_media(
                            chat_id=message.from_user.id,
                            file_id=file_id,
                            caption=f_caption,
                            protect_content=settings.get('file_secure', PROTECT_CONTENT),
                            reply_markup=InlineKeyboardMarkup(btn)
                        )
                    send_allfiles.append(msg)
                k = await client.send_message(chat_id=message.from_user.id, text=script.DEL_MSG.format(get_time(DELETE_TIME)), parse_mode=enums.ParseMode.HTML)

                await asyncio.sleep(DELETE_TIME)
                if send_allfiles:
                    await client.delete_messages(chat_id=message.from_user.id, message_ids=[x.id for x in send_allfiles])
                await k.edit_text("<b>আপনার সব ভিডিও/ফাইল সফলভাবে মুছে ফেলা হয়েছে !\nঅনুগ্রহ করে আবার সার্চ করুন</b>")
                return
            except MediaEmpty:
                await delete_file_from_db(file_id)
                await message.reply('<b>⚠️ ফাইলটি আর পাওয়া যাচ্ছে না, তাই তালিকা থেকে সরিয়ে দেওয়া হয়েছে।</b>')
                return
            except Exception as e:
                logger.exception("Error in allfiles handler: %s", e)
                return

        settings = await get_settings(int(grp_id))
        if not files_:
            file_id = decoded_file_id
            try:
                details = await get_file_details(file_id)
                cover = None
                is_video = False
                if details:
                    if COVERX:
                        cover = details[0].cover if details[0].cover else None
                    is_video = details[0].file_type == 'video'
                btn = await stream_buttons(message.from_user.id, file_id)
                if is_video:
                    msg = await client.send_video(
                        chat_id=message.from_user.id,
                        video=file_id,
                        video_cover=cover,
                        protect_content=settings.get('file_secure', PROTECT_CONTENT),
                        reply_markup=InlineKeyboardMarkup(btn)
                    )
                else:
                    msg = await client.send_cached_media(
                        chat_id=message.from_user.id,
                        file_id=file_id,
                        protect_content=settings.get('file_secure', PROTECT_CONTENT),
                        reply_markup=InlineKeyboardMarkup(btn)
                    )

                filetype = msg.media
                file = getattr(msg, filetype.value)
                title = clean_filename(file.file_name)
                size=get_size(file.file_size)
                f_caption = f"<code>{title}</code>"
                settings = await get_settings(int(grp_id))
                DREAMX_CAPTION = settings.get('caption', CUSTOM_FILE_CAPTION)
                if DREAMX_CAPTION:
                    try:
                        f_caption=DREAMX_CAPTION.format(file_name= '' if title is None else title, file_size='' if size is None else size, file_caption='')
                    except Exception as e:
                        logger.warning("Failed to format caption: %s", e)
                        f_caption = f"<code>{title}</code>"
                await msg.edit_caption(f_caption, reply_markup=InlineKeyboardMarkup(btn))
                k = await msg.reply(script.DEL_MSG.format(get_time(DELETE_TIME)), parse_mode=enums.ParseMode.HTML)
                await asyncio.sleep(DELETE_TIME)
                await msg.delete()
                await k.edit_text("<b>আপনার ভিডিও / ফাইল সফলভাবে মুছে ফেলা হয়েছে !!</b>")
                return
            except MediaEmpty:
                await delete_file_from_db(file_id)
                return await message.reply('<b>⚠️ ফাইলটি আর পাওয়া যাচ্ছে না, তাই তালিকা থেকে সরিয়ে দেওয়া হয়েছে।</b>')
            except Exception as e:
                logger.exception("Error in file details: %s", e)
                pass
            return await message.reply('<b>❌ এমন কোনো ফাইল নেই !</b>')

        files = files_[0]
        title = clean_filename(files.file_name)
        size = get_size(files.file_size)
        cover = files.cover if files.cover else None
        f_caption = files.caption
        settings = await get_settings(int(grp_id))            
        DREAMX_CAPTION = settings.get('caption', CUSTOM_FILE_CAPTION)
        if DREAMX_CAPTION:
            try:
                f_caption=DREAMX_CAPTION.format(file_name= '' if title is None else title, file_size='' if size is None else size, file_caption='' if f_caption is None else f_caption)
            except Exception as e:
                logger.warning("Failed to format caption: %s", e)
                f_caption = clean_filename(files.file_name)
        if f_caption is None:
            f_caption = clean_filename(files.file_name)
        btn = await stream_buttons(message.from_user.id, file_id)
        if files.file_type == 'video':
            msg = await client.send_video(
                chat_id=message.from_user.id,
                video=file_id,
                caption=f_caption,
                video_cover=cover,
                protect_content=settings.get('file_secure', PROTECT_CONTENT),
                reply_markup=InlineKeyboardMarkup(btn)
            )
        else:
            msg = await client.send_cached_media(
                chat_id=message.from_user.id,
                file_id=file_id,
                caption=f_caption,
                protect_content=settings.get('file_secure', PROTECT_CONTENT),
                reply_markup=InlineKeyboardMarkup(btn)
            )
        
        k = await msg.reply(script.DEL_MSG.format(get_time(DELETE_TIME)), parse_mode=enums.ParseMode.HTML)
        await asyncio.sleep(DELETE_TIME)
        await msg.delete()
        await k.edit_text("<b>আপনার ভিডিও / ফাইল সফলভাবে মুছে ফেলা হয়েছে !!</b>")
        return
    except StopPropagation:
        raise
    except MediaEmpty:
        await delete_file_from_db(file_id)
        return await message.reply('<b>⚠️ ফাইলটি আর পাওয়া যাচ্ছে না, তাই তালিকা থেকে সরিয়ে দেওয়া হয়েছে।</b>')
    except Exception as e:
        logger.exception(f"Error In /start command - {e}")
        pass

async def stream_buttons(user_id: int, file_id: str):
    if STREAM_MODE and not PREMIUM_STREAM_MODE:
        return [
            [InlineKeyboardButton('🚀 দ্রুত ডাউনলোড / অনলাইনে দেখুন 🖥️', callback_data=f'generate_stream_link:{file_id}')],
            [InlineKeyboardButton('ℹ️ অডিও ও সাবটাইটেলের তথ্য দেখুন ℹ️', callback_data=f'extract_data:{file_id}')],
            [InlineKeyboardButton('📌 আপডেট চ্যানেলে যোগ দিন 📌', url=UPDATE_CHNL_LNK)]
        ]
    elif STREAM_MODE and PREMIUM_STREAM_MODE:
        if not await db.has_premium_access(user_id):
            return [
                [InlineKeyboardButton('🚀 দ্রুত ডাউনলোড / অনলাইনে দেখুন 🖥️', callback_data='prestream')],
                [InlineKeyboardButton('ℹ️ অডিও ও সাবটাইটেলের তথ্য দেখুন ℹ️', callback_data='prestream')],
                [InlineKeyboardButton('📌 আপডেট চ্যানেলে যোগ দিন 📌', url=UPDATE_CHNL_LNK)]
            ]
        else:
            return [
                [InlineKeyboardButton('🚀 দ্রুত ডাউনলোড / অনলাইনে দেখুন 🖥️', callback_data=f'generate_stream_link:{file_id}')],
                [InlineKeyboardButton('ℹ️ অডিও ও সাবটাইটেলের তথ্য দেখুন ℹ️', callback_data=f'extract_data:{file_id}')],
                [InlineKeyboardButton('📌 আপডেট চ্যানেলে যোগ দিন 📌', url=UPDATE_CHNL_LNK)]
            ]
    else:
        return [[InlineKeyboardButton('📌 আপডেট চ্যানেলে যোগ দিন 📌', url=UPDATE_CHNL_LNK)]]
    
@Client.on_message(filters.command('logs') & filters.user(ADMINS))
async def log_file(client, message):
    """Send log file"""
    try:
        await message.reply_document('DreamXlogs.txt', caption="📑 **লগ**")
    except Exception as e:
        await message.reply(str(e))

@Client.on_message(filters.command('save') & filters.user(ADMINS))
async def save_file_handler(client, message):
    """Save file to database"""
    reply = message.reply_to_message
    if reply and reply.media:
        msg = await message.reply("প্রসেস হচ্ছে...⏳")
    else:
        await message.reply('যে ফাইলটি সংরক্ষণ করতে চান, সেটিতে /save দিয়ে রিপ্লাই দিন')
        return

    try:
        for file_type in ("document", "video", "audio"):
            media = getattr(reply, file_type, None)
            if media is not None:
                break
        else:
            await msg.edit('এটি সমর্থিত ফাইল ফরম্যাট নয়')
            return
        
        file_id, file_ref = unpack_new_file_id(media.file_id)
        media.file_type = file_type
        media.caption = reply.caption
        success, status = await save_file(media)
        if success:
            await msg.edit('ফাইলটি সফলভাবে ডাটাবেসে সংরক্ষণ করা হয়েছে ✅')
        elif status == 0:
            await msg.edit('ফাইলটি ইতিমধ্যে ডাটাবেসে আছে ⚠️')
        elif status == 2:
            await msg.edit('ত্রুটি: ফাইল যাচাই ব্যর্থ হয়েছে ❌')
        else:
            await msg.edit('ত্রুটি: ফাইল সংরক্ষণ করা যায়নি ❌')
    except Exception as e:
        logger.exception("Error saving file: %s", e)
        await msg.edit(f'একটি অপ্রত্যাশিত ত্রুটি ঘটেছে: {e} ❌')


@Client.on_message(filters.command('delete') & filters.user(ADMINS))
async def delete(client, message):
    """Delete file from database"""
    reply = message.reply_to_message
    if reply and reply.media:
        msg = await message.reply("প্রসেস হচ্ছে...⏳")
    else:
        await message.reply('যে ফাইলটি মুছতে চান, সেটিতে /delete দিয়ে রিপ্লাই দিন')
        return

    for file_type in ("document", "video", "audio"):
        media = getattr(reply, file_type, None)
        if media is not None:
            break
    else:
        await msg.edit('এটি সমর্থিত ফাইল ফরম্যাট নয়')
        return
    
    file_id, file_ref = unpack_new_file_id(media.file_id)
    if await Media.count_documents({'file_id': file_id}):
        result = await Media.collection.delete_one({
            '_id': file_id,
        })
    else:
        result = await Media2.collection.delete_one({
            '_id': file_id,
        })
    if result.deleted_count:
        await msg.edit('ফাইলটি সফলভাবে ডাটাবেস থেকে মুছে ফেলা হয়েছে ✅')
    else:
        file_name = re.sub(r"(_|\-|\.|\+)", " ", str(media.file_name))
        result = await Media.collection.delete_many({
            'file_name': file_name,
            'file_size': media.file_size,
            'mime_type': media.mime_type
            })
        if result.deleted_count:
            await msg.edit('ফাইলটি সফলভাবে ডাটাবেস থেকে মুছে ফেলা হয়েছে ✅')
        else:
            result = await Media2.collection.delete_many({
                'file_name': file_name,
                'file_size': media.file_size,
                'mime_type': media.mime_type
            })
            if result.deleted_count:
                await msg.edit('ফাইলটি সফলভাবে ডাটাবেস থেকে মুছে ফেলা হয়েছে')
            else:
                result = await Media.collection.delete_many({
                    'file_name': media.file_name,
                    'file_size': media.file_size,
                    'mime_type': media.mime_type
                })
                if result.deleted_count:
                    await msg.edit('ফাইলটি সফলভাবে ডাটাবেস থেকে মুছে ফেলা হয়েছে ✅')
                else:
                    result = await Media2.collection.delete_many({
                        'file_name': media.file_name,
                        'file_size': media.file_size,
                        'mime_type': media.mime_type
                    })
                    if result.deleted_count:
                        await msg.edit('ফাইলটি সফলভাবে ডাটাবেস থেকে মুছে ফেলা হয়েছে ✅')
                    else:
                        await msg.edit('ডাটাবেসে ফাইলটি পাওয়া যায়নি ❌')


@Client.on_message(filters.command('deleteall') & filters.user(ADMINS))
async def delete_all_index(client, message):
    await message.reply_text(
        'এতে আপনার সব ইনডেক্স করা ফাইল মুছে যাবে !\nআপনি কি তবুও চালিয়ে যেতে চান ?',
        reply_markup=InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        text="⚠️ হ্যাঁ ⚠️", callback_data="autofilter_delete", style=enums.ButtonStyle.DANGER
                    )
                ],
                [
                    InlineKeyboardButton(
                        text="❌ না ❌", callback_data="close_data"
                    )
                ],
            ]
        ),
    )

@Client.on_message(filters.command('settings'))
async def settings(client, message):
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return await message.reply("আপনি বেনামী অ্যাডমিন।")
    chat_type = message.chat.type
    if chat_type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        grp_id = message.chat.id
        if not await is_check_admin(client, grp_id, message.from_user.id):
            return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
        await db.connect_group(grp_id, user_id)
        btn = [[
                InlineKeyboardButton("👤 প্রাইভেট চ্যাটে খুলুন 👤", callback_data=f"opnsetpm#{grp_id}")
              ],[
                InlineKeyboardButton("👥 এখানে খুলুন 👥", callback_data=f"opnsetgrp#{grp_id}")
              ]]
        await message.reply_text(
                text="<b>আপনি কোথায় সেটিংস মেনু খুলতে চান ? ⚙️</b>",
                reply_markup=InlineKeyboardMarkup(btn),
                link_preview_options=LinkPreviewOptions(is_disabled=True),
                parse_mode=enums.ParseMode.HTML
        )
    elif chat_type == enums.ChatType.PRIVATE:
        connected_groups = await db.get_connected_grps(user_id)
        if not connected_groups:
            return await message.reply_text("কোনো সংযুক্ত গ্রুপ পাওয়া যায়নি ।")
        group_list = []
        for group in connected_groups:
            try:
                Chat = await client.get_chat(group)
                group_list.append([ InlineKeyboardButton(text=Chat.title, callback_data=f"grp_pm#{Chat.id}") ])
            except Exception:
                pass
        await message.reply_text(
                    "⚠️ যে গ্রুপের সেটিংস পরিবর্তন করতে চান, সেটি নির্বাচন করুন।\n\n"
                    "আপনার গ্রুপটি এখানে না দেখালে,\n"
                    "সেই গ্রুপে /reload ব্যবহার করুন, তাহলে এটি এখানে দেখা যাবে।",
                    reply_markup=InlineKeyboardMarkup(group_list)
                )

@Client.on_message(filters.command('reload'))
async def connect_group(client, message):
    if not message.from_user:
        return await message.reply_text("বেনামী অ্যাডমিন হিসেবে এই কমান্ড চলবে না।")
    user_id = message.from_user.id
    if message.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        if not await is_check_admin(client, message.chat.id, user_id):
            return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
        await db.connect_group(message.chat.id, user_id)
        await message.reply_text("গ্রুপ রিলোড হয়েছে ✅ এখন আপনি PM থেকে এই গ্রুপটি পরিচালনা করতে পারবেন।")
    elif message.chat.type == enums.ChatType.PRIVATE:
        if len(message.command) < 2:
            await message.reply_text("উদাহরণ: /reload 123456789")
            return
        try:
            group_id = int(message.command[1])
            if not await is_check_admin(client, group_id, user_id):
                await message.reply_text(script.NT_ADMIN_ALRT_TXT)
                return
            chat = await client.get_chat(group_id)
            await db.connect_group(group_id, user_id)
            await message.reply_text(f"সফলভাবে সংযুক্ত হয়েছে ✅ {chat.title} PM-এর সাথে।")
        except Exception:
            await message.reply_text("অবৈধ গ্রুপ আইডি অথবা ত্রুটি ঘটেছে।")

@Client.on_message(filters.command('set_template'))
async def save_template(client, message):
    sts = await message.reply("টেমপ্লেট যাচাই করা হচ্ছে...")
    user_id = message.from_user.id if message.from_user else None
    if not user_id:
        return await message.reply("আপনি বেনামী অ্যাডমিন।")

    if message.chat.type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await sts.edit("⚠️ এই কমান্ডটি গ্রুপ চ্যাটে ব্যবহার করুন।")

    group_id = message.chat.id
    title = message.chat.title
    if not await is_check_admin(client, group_id, user_id):
        await message.reply_text(script.NT_ADMIN_ALRT_TXT)
        return
    if len(message.command) < 2:
        return await sts.edit("⚠️ কোনো টেমপ্লেট দেওয়া হয়নি!")

    template = message.text.split(" ", 1)[1]
    await save_group_settings(group_id, 'template', template)
    await sts.edit(
        f"✅ <code>{title}</code>-এর টেমপ্লেট সফলভাবে আপডেট করা হয়েছে:\n\n{template}"
    )


# Must add REQST_CHANNEL and SUPPORT_CHAT_ID to use this feature
@Client.on_message((filters.command("request") | filters.regex(r"(?i)#request")) & filters.group)
async def requests(client, message):
    if message.chat.id != SUPPORT_CHAT_ID:
        return
    if not message.from_user:
        return await message.reply_text("<b>⚠️ আপনাকে শনাক্ত করা যাচ্ছে না।</b>")
    
    reporter = str(message.from_user.id)
    mention = message.from_user.mention

    if message.reply_to_message:
        target_msg = message.reply_to_message
        content = target_msg.text or target_msg.caption or ""
        msg_link = target_msg.link
    else:
        content = message.text or message.caption or ""
        content = re.sub(r"(?i)[#/]?request", "", content).strip()
        msg_link = message.link

    content = content.strip()
    if len(content) < 3:
        return await message.reply_text("<b>আপনার অনুরোধ সম্পর্কে লিখতে হবে [কমপক্ষে 3টি অক্ষর]। অনুরোধ খালি রাখা যাবে না।</b>")
    
    reported_post: Message | None = None
    try:
        btn = [[
            InlineKeyboardButton('অনুরোধ দেখুন', url=msg_link),
            InlineKeyboardButton('অপশন দেখুন', callback_data=f'show_option#{reporter}')
        ]]
        req_text = f"<b>📝 অনুরোধ : <u>{content}</u>\n\n📚 অনুরোধ করেছেন : {mention}\n📖 অনুরোধকারীর আইডি : {reporter}\n\n</b>"
        warning_text = "<b>⚠️ অনুরোধ চ্যানেল সেট করা হয়নি।</b>"
        if REQST_CHANNEL is not None:
            try:
                reported_post = await client.send_message(chat_id=REQST_CHANNEL, text=req_text, reply_markup=InlineKeyboardMarkup(btn))
            except Exception:
                for admin in ADMINS:
                    await client.send_message(chat_id=admin, text=warning_text)
                    reported_post = await client.send_message(chat_id=admin, text=req_text, reply_markup=InlineKeyboardMarkup(btn))
        else:
            for admin in ADMINS:
                await client.send_message(chat_id=admin, text=warning_text)
                reported_post = await client.send_message(chat_id=admin, text=req_text, reply_markup=InlineKeyboardMarkup(btn))
    except Exception:
        logger.exception("Request failed")
        return await message.reply_text( "<b>⚠️ কিছু একটা সমস্যা হয়েছে। পরে আবার চেষ্টা করুন।</b>")

    if reported_post and REQST_CHANNEL is not None:
        try:
            invite_link = REQUEST_INVITE_LINK_CACHE.get(REQST_CHANNEL)
            if not invite_link:
                try:
                    link = await client.create_chat_invite_link(int(REQST_CHANNEL))
                    invite_link = link.invite_link
                    REQUEST_INVITE_LINK_CACHE[REQST_CHANNEL] = invite_link
                except Exception:
                    logger.exception("Failed to create invite link")
                    invite_link = None
            if invite_link:
                btn = [[InlineKeyboardButton('চ্যানেলে যোগ দিন', url=invite_link)]]
                if getattr(reported_post, "link", None):
                    btn[0].append(InlineKeyboardButton('অনুরোধ দেখুন', url=reported_post.link))
                await message.reply_text("<b>আপনার অনুরোধ যোগ করা হয়েছে! অনুগ্রহ করে কিছুক্ষণ অপেক্ষা করুন।\n\nআগে চ্যানেলে যোগ দিন এবং অনুরোধটি দেখুন।</b>", reply_markup=InlineKeyboardMarkup(btn))
            else:
                await message.reply_text("<b>আপনার অনুরোধ যোগ করা হয়েছে! অনুগ্রহ করে কিছুক্ষণ অপেক্ষা করুন।</b>")
        except Exception:
            logger.exception("Failed to send request confirmation")
            await message.reply_text("<b>⚠️ কিছু একটা সমস্যা হয়েছে। পরে আবার চেষ্টা করুন।</b>")

@Client.on_message(filters.command("send") & filters.user(ADMINS))
async def send_msg(client, message):
    if message.reply_to_message:
        parts = message.text.split(" ", 1)
        if len(parts) < 2:
            return await message.reply_text("<b>টার্গেট চ্যাট আইডি ব্যবহার করে যেকোনো মেসেজের রিপ্লাই হিসেবে এই কমান্ডটি ব্যবহার করুন। যেমন:  /send ইউজারআইডি</b>")
        try:
            target_id = int(parts[1])
        except ValueError:
            target_id = parts[1]
        try:
            user = await client.get_users(target_id)
            if await db.is_user_exist(user.id):
                await message.reply_to_message.copy(int(user.id))
                await message.reply_text(f"<b>আপনার মেসেজ সফলভাবে পাঠানো হয়েছে {user.mention}-এর কাছে।</b>")
            else:
                await message.reply_text("<b>এই ব্যবহারকারী এখনো এই বটটি চালু করেননি !</b>")
        except UserIsBlocked:
            await message.reply_text("<b>এই ব্যবহারকারী বটটিকে ব্লক করেছেন !</b>")
        except PeerIdInvalid:
            await message.reply_text("<b>অবৈধ ইউজার আইডি, অথবা বট এখনো এই ব্যবহারকারীর সঙ্গে পরিচিত হয়নি !</b>")
        except InputUserDeactivated:
            await message.reply_text("<b>এই ব্যবহারকারীর অ্যাকাউন্ট মুছে ফেলা হয়েছে / নিষ্ক্রিয় করা হয়েছে !</b>")
        except Exception as e:
            await message.reply_text(f"<b>ত্রুটি: {e}</b>")
    else:
        await message.reply_text("<b>টার্গেট চ্যাট আইডি ব্যবহার করে যেকোনো মেসেজের রিপ্লাই হিসেবে এই কমান্ডটি ব্যবহার করুন। যেমন:  /send ইউজারআইডি</b>")

@Client.on_message(filters.command("deletefiles") & filters.user(ADMINS))
async def deletemultiplefiles(client, message):
    chat_type = message.chat.type
    if chat_type != enums.ChatType.PRIVATE:
        return await message.reply_text(f"<b>হ্যালো {message.from_user.mention}, এই কমান্ডটি গ্রুপে কাজ করবে না। এটি শুধু আমার PM-এ কাজ করে !</b>")

    try:
        keyword = message.text.split(" ", 1)[1]
    except Exception:
        return await message.reply_text(f"<b>হ্যালো {message.from_user.mention}, ফাইল মুছতে কমান্ডের সঙ্গে একটি কীওয়ার্ড দিন।</b>")
    k = await client.send_message(chat_id=message.chat.id, text=f"<b>ডাটাবেসে আপনার অনুসন্ধান {keyword}-এর জন্য ফাইল খোঁজা হচ্ছে... অনুগ্রহ করে অপেক্ষা করুন...</b>")
    files, total = await get_bad_files(keyword)
    total = len(files)
    if total == 0:
        await k.edit_text(f"<b>আপনার অনুসন্ধান {keyword}-এর জন্য কোনো ফাইল পাওয়া যায়নি !</b>")
        await asyncio.sleep(DELETE_TIME)
        await k.delete()
        return
    await k.delete()
    btn = [[
       InlineKeyboardButton("⚠️ হ্যাঁ, চালিয়ে যান ! ⚠️", callback_data=f"killfilesdq#{keyword}")
       ],[
       InlineKeyboardButton("❌ না, কাজটি বাতিল করুন ! ❌", callback_data="close_data", style=enums.ButtonStyle.DANGER)
    ]]
    await message.reply_text(
        text=f"<b>আপনার অনুসন্ধান {keyword}-এর জন্য {total}টি ফাইল পাওয়া গেছে !\n\nআপনি কি মুছতে চান?</b>",
        reply_markup=InlineKeyboardMarkup(btn),
        parse_mode=enums.ParseMode.HTML
    )


@Client.on_callback_query(filters.regex("topsearch"))
async def topsearch_callback(client, callback_query):
    def is_alphanumeric(string):
        return bool(re.match('^[a-zA-Z0-9 ]*$', string))

    limit = 20
    top_messages = await mdb.get_top_messages(limit)
    seen_messages = set()
    truncated_messages = []
    for msg in top_messages:
        msg_lower = msg.lower()
        if msg_lower not in seen_messages and is_alphanumeric(msg):
            seen_messages.add(msg_lower)
            if len(msg) > 35:
                truncated_messages.append(msg[:32] + "...")
            else:
                truncated_messages.append(msg)
    keyboard = [truncated_messages[i:i+2] for i in range(0, len(truncated_messages), 2)]
    reply_markup = ReplyKeyboardMarkup(
        keyboard,
        one_time_keyboard=True,
        resize_keyboard=True,
        placeholder="দিনের সবচেয়ে বেশি সার্চ"
    )
    await callback_query.message.reply_text(
        "<b>দিনের শীর্ষ সার্চ 👇</b>",
        reply_markup=reply_markup
    )
    await callback_query.answer()

@Client.on_message(filters.command('top_search'))
async def top(_, message):
    def is_alphanumeric(string):
        return bool(re.match('^[a-zA-Z0-9 ]*$', string))
    try:
        limit = int(message.command[1])
    except (IndexError, ValueError):
        limit = 20
    top_messages = await mdb.get_top_messages(limit)
    seen_messages = set()
    truncated_messages = []
    for msg in top_messages:
        msg_lower = msg.lower()
        if msg_lower not in seen_messages and is_alphanumeric(msg):
            seen_messages.add(msg_lower)
            if len(msg) > 35:
                truncated_messages.append(msg[:32] + "...")
            else:
                truncated_messages.append(msg)
    keyboard = [truncated_messages[i:i+2] for i in range(0, len(truncated_messages), 2)]
    reply_markup = ReplyKeyboardMarkup(
        keyboard,
        one_time_keyboard=True,
        resize_keyboard=True,
        placeholder="দিনের সবচেয়ে বেশি সার্চ"
    )
    await message.reply_text(
        "<b>দিনের শীর্ষ সার্চ 👇</b>",
        reply_markup=reply_markup
    )

@Client.on_message(filters.command('trendlist'))
async def trendlist(client, message):
    def is_alphanumeric(string):
        return bool(re.match('^[a-zA-Z0-9 ]*$', string))
    limit = 31
    if len(message.command) > 1:
        try:
            limit = int(message.command[1])
        except ValueError:
            await message.reply_text(
                "অবৈধ সংখ্যার ফরম্যাট।\nঅনুগ্রহ করে /trendlist কমান্ডের পরে একটি সঠিক সংখ্যা দিন।"
            )
            return
    try:
        top_messages = await mdb.get_top_messages(limit)
    except Exception as e:
        await message.reply_text(f"মেসেজ আনতে ত্রুটি: {str(e)}")
        return

    if not top_messages:
        await message.reply_text("কোনো শীর্ষ মেসেজ পাওয়া যায়নি।")
        return
    seen_messages = set()
    truncated_messages = []

    for msg in top_messages:
        msg_lower = msg.lower()
        if msg_lower not in seen_messages and is_alphanumeric(msg):
            seen_messages.add(msg_lower)
            truncated_messages.append(msg[:32] + '...' if len(msg) > 35 else msg)

    if not truncated_messages:
        await message.reply_text("কোনো বৈধ শীর্ষ মেসেজ পাওয়া যায়নি।")
        return
    formatted_list = "\n".join([f"{i+1}. <b>{msg}</b>" for i, msg in enumerate(truncated_messages)])
    additional_message = (
        "⚡️ উপরের সব ফলাফল এসেছে ব্যবহারকারীরা যা সার্চ করেছেন তা থেকে। "
        "সেগুলো ঠিক যেভাবে সার্চ করা হয়েছিল সেভাবেই আপনাকে দেখানো হয়েছে, "
        "মালিকের পক্ষ থেকে কোনো পরিবর্তন ছাড়াই।"
    )
    formatted_list += f"\n\n{additional_message}"
    reply_text = f"<b>দিনের শীর্ষ {len(truncated_messages)} ট্রেন্ডিং 👇:</b>\n\n{formatted_list}"
    await message.reply_text(reply_text)

@Client.on_message(filters.private & filters.command("pm_search") & filters.user(ADMINS))
async def set_pm_search(client, message):
    bot_id = client.me.id
    try:
        option = message.text.split(" ", 1)[1].strip().lower()
        enable_status = option in ['on', 'true']
    except (IndexError, ValueError):
        await message.reply_text("<b>💔 অবৈধ অপশন। কমান্ডের পরে 'on' অথবা 'off' পাঠান।.</b>")
        return
    try:
        await db.update_pm_search_status(bot_id, enable_status)
        response_text = (
            "<b> PM সার্চ চালু হয়েছে ✅</b>" if enable_status
            else "<b> PM সার্চ বন্ধ হয়েছে ❌</b>"
        )
        await message.reply_text(response_text)
    except Exception as e:
        logger.error(f"Error in set_pm_search: {e}")
        await message.reply_text(f"<b>❗ একটি ত্রুটি ঘটেছে: {e}</b>")

@Client.on_message(filters.private & filters.command("movie_update") & filters.user(ADMINS))
async def set_movie_update_notification(client, message):
    bot_id = client.me.id
    try:
        option = message.text.split(" ", 1)[1].strip().lower()
        enable_status = option in ['on', 'true']
    except (IndexError, ValueError):
        await message.reply_text("<b>💔 অবৈধ অপশন। কমান্ডের পরে 'on' অথবা 'off' পাঠান।</b>")
        return
    try:
        await db.update_movie_update_status(bot_id, enable_status)
        response_text = (
            "<b>মুভি আপডেট নোটিফিকেশন চালু হয়েছে ✅</b>" if enable_status
            else "<b>মুভি আপডেট নোটিফিকেশন বন্ধ হয়েছে ❌</b>"
        )
        await message.reply_text(response_text)
    except Exception as e:
        logger.error(f"Error in set_movie_update_notification: {e}")
        await message.reply_text(f"<b>❗ একটি ত্রুটি ঘটেছে: {e}</b>")

@Client.on_message(filters.command("restart") & filters.user(ADMINS))
async def stop_button(client, message):
    msg = await client.send_message(text="<b><i>বট রিস্টার্ট হচ্ছে</i></b>", chat_id=message.chat.id)
    await asyncio.sleep(3)
    await msg.edit("<b><i><u>বট রিস্টার্ট হয়েছে</u> ✅</i></b>")
    os.execl(sys.executable, sys.executable, *sys.argv)

@Client.on_message(filters.command("del_msg") & filters.user(ADMINS))
async def del_msg(client, message):
    confirm_markup = InlineKeyboardMarkup([[
        InlineKeyboardButton("হ্যাঁ", callback_data="confirm_del_yes"),
        InlineKeyboardButton("না", callback_data="confirm_del_no")
    ]])
    sent_message = await message.reply_text(
        "⚠️ আপনি কি নিশ্চিত যে আপডেট চ্যানেলের তালিকা মুছে ফেলতে চান ?\n\n আপনি কি তবুও চালিয়ে যেতে চান ?",
        reply_markup=confirm_markup
    )
    await asyncio.sleep(60)
    try:
        await sent_message.delete()
    except Exception as e:
        logger.error("Error deleting the message: %s", e)

@Client.on_callback_query(filters.regex('^confirm_del_'))
async def confirmation_handler(client, callback_query):
    if callback_query.from_user.id not in ADMINS:
        return await callback_query.answer("আপনার এটি করার যথেষ্ট অধিকার নেই!", show_alert=True)
    action = callback_query.data.split("_")[-1]
    if action == "yes":
        await db.delete_all_msg()
        await callback_query.message.edit_text('🧹 আপডেট চ্যানেলের তালিকা সফলভাবে মুছে ফেলা হয়েছে ✅')
    elif action == "no":
        await callback_query.message.delete()
    await callback_query.answer()

@Client.on_message(filters.command('set_caption'))
async def save_caption(client, message):
    chat_type = message.chat.type
    if chat_type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await message.reply_text("<b>এই কমান্ডটি গ্রুপে ব্যবহার করুন...</b>")
    grp_id = message.chat.id
    title = message.chat.title
    if not await is_check_admin(client, grp_id, message.from_user.id):
        return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
    try:
        invite_link = await client.export_chat_invite_link(grp_id)
    except Exception:
        invite_link = "No Link Available"
    try:
        caption = message.text.split(" ", 1)[1]
    except Exception:
        return await message.reply_text("<code>এর সঙ্গে একটি ক্যাপশন দিন।\n\nউদাহরণ -\n\nফাইলের নামের জন্য পাঠান <code>{file_name}</code>\nফাইলের আকারের জন্য পাঠান <code>{file_size}</code>\n\n<code>/set_caption {file_name}</code></code>")
    await save_group_settings(grp_id, 'caption', caption)
    await message.reply_text(f"{title}-এর ক্যাপশন সফলভাবে পরিবর্তন করা হয়েছে\n\nক্যাপশন - {caption}", link_preview_options=LinkPreviewOptions(is_disabled=True))
    await client.send_message(LOG_CHANNEL, f"#Set_Caption\n\nগ্রুপের নাম : {title}\n\nগ্রুপ আইডি: {grp_id}\nইনভাইট লিংক : {invite_link}\n\nআপডেট করেছেন : {message.from_user.username}")


@Client.on_message(filters.command(["set_tutorial", "set_tutorial_2", "set_tutorial_3"]))
async def set_tutorial(client, message: Message):
    grp_id = message.chat.id
    title = message.chat.title
    chat_type = message.chat.type
    if chat_type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await message.reply_text(
            f"<b>এই কমান্ডটি গ্রুপে ব্যবহার করুন...\n\nগ্রুপের নাম: {title}\nগ্রুপ আইডি: {grp_id}</b>"
        )
    if not await is_check_admin(client, grp_id, message.from_user.id):
        return await message.reply_text(script.NT_ADMIN_ALRT_TXT)

    try:
        tutorial_link = message.text.split(" ", 1)[1]
    except IndexError:
        return await message.reply_text(
            f"<b>কমান্ড অসম্পূর্ণ !!\n\nএভাবে ব্যবহার করুন -</b>\n\n"
            f"<code>/{message.command[0]} https://t.me/MovixUniverse</code>"
        )
    if message.command[0] == "set_tutorial":
        tutorial_key = "tutorial"
    else:
        tutorial_key = f"tutorial_{message.command[0].split('_', 2)[2]}"

    await save_group_settings(grp_id, tutorial_key, tutorial_link)
    invite_link = await client.export_chat_invite_link(grp_id)
    await message.reply_text(
        f"<b>{title}-এর জন্য {tutorial_key.replace('_', ' ').title()} সফলভাবে পরিবর্তন করা হয়েছে</b>\n\n"
        f"লিংক - {tutorial_link}",
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )
    await client.send_message(
        LOG_CHANNEL,
        f"#Set_{tutorial_key.title()}_Video\n\n"
        f"গ্রুপের নাম : {title}\n"
        f"গ্রুপ আইডি : {grp_id}\n"
        f"ইনভাইট লিংক : {invite_link}\n"
        f"আপডেট করেছেন : {message.from_user.mention}"
    )


async def handle_shortner_command(c, m, shortner_key, api_key, log_prefix, fallback_url, fallback_api):
    grp_id = m.chat.id
    if not await is_check_admin(c, grp_id, m.from_user.id):
        return await m.reply_text(script.NT_ADMIN_ALRT_TXT)
    if len(m.command) != 3:
        return await m.reply(
            f"<b>এই কমান্ডটি এভাবে ব্যবহার করুন -\n\n`/{m.command[0]} your-shortener-domain.com your_api_key_here`</b>"
        )
    sts = await m.reply("<b>♻️ যাচাই করা হচ্ছে...</b>")
    await asyncio.sleep(1.2)
    await sts.delete()
    if m.chat.type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await m.reply_text("<b>এই কমান্ডটি গ্রুপে ব্যবহার করুন...</b>")
    custom_flag = 'custom_shortner' if shortner_key == 'shortner' else f'custom_{shortner_key}'
    try:
        URL = m.command[1]
        API = m.command[2]
        masked_api = f"{API[:4]}••••" if len(API) > 4 else "সেট করা আছে"
        await save_group_settings(grp_id, shortner_key, URL)
        await save_group_settings(grp_id, api_key, API)
        await save_group_settings(grp_id, custom_flag, True)
        await m.reply_text(f"<b><u>✅ শর্টনার যোগ করা হয়েছে</u>\n\nসাইট - `{URL}`\nএপিআই - `{masked_api}`</b>")
        user_id = m.from_user.id
        user_info = f"@{m.from_user.username}" if m.from_user.username else f"{m.from_user.mention}"
        link = (await c.get_chat(m.chat.id)).invite_link
        grp_link = f"[{m.chat.title}]({link})"
        log_message = (
            f"#{log_prefix}\n\nনাম - {user_info}\n\nআইডি - `{user_id}`"
            f"\n\nসাইট - {URL}\n\nএপিআই - `{masked_api}`"
            f"\n\nগ্রুপ - {grp_link}\nগ্রুপ আইডি - `{grp_id}`"
        )
        await c.send_message(LOG_CHANNEL, log_message, link_preview_options=LinkPreviewOptions(is_disabled=True))
    except Exception as e:
        await save_group_settings(grp_id, shortner_key, fallback_url)
        await save_group_settings(grp_id, api_key, fallback_api)
        await save_group_settings(grp_id, custom_flag, False)
        await m.reply_text(
            f"<b><u>💢 ত্রুটি ঘটেছে!</u>\n\n"
            f"ডিফল্ট শর্টনার প্রয়োগ করা হয়েছে\n"
            f"পরিবর্তন করতে চাইলে একটি বৈধ সাইট ও এপিআই কী দিয়ে চেষ্টা করুন।\n\n"
            f"যেমন:\n\n`/{m.command[0]} your-shortener-domain.com your_api_key_here`\n\n"
            f"💔 ত্রুটি - <code>{e}</code></b>"
        )

@Client.on_message(filters.command('set_shortner'))
async def set_shortner(c, m):
    await handle_shortner_command(c, m, 'shortner', 'api', 'New_Shortner_Set_For_1st_Verify', SHORTENER_WEBSITE, SHORTENER_API)

@Client.on_message(filters.command('set_shortner_2'))
async def set_shortner_2(c, m):
    await handle_shortner_command(c, m, 'shortner_two', 'api_two', 'New_Shortner_Set_For_2nd_Verify', SHORTENER_WEBSITE2, SHORTENER_API2)

@Client.on_message(filters.command('set_shortner_3'))
async def set_shortner_3(c, m):
    await handle_shortner_command(c, m, 'shortner_three', 'api_three', 'New_Shortner_Set_For_3rd_Verify', SHORTENER_WEBSITE3, SHORTENER_API3)

@Client.on_message(filters.command('set_log_channel'))
async def set_log(client, message):
    grp_id = message.chat.id
    title = message.chat.title
    if not await is_check_admin(client, grp_id, message.from_user.id):
        return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
    if len(message.text.split()) == 1:
        await message.reply("<b>এই কমান্ডটি এভাবে ব্যবহার করুন - \n\n`/set_log_channel -100******`</b>")
        return
    sts = await message.reply("<b>♻️ যাচাই করা হচ্ছে...</b>")
    await asyncio.sleep(1.2)
    await sts.delete()
    chat_type = message.chat.type
    if chat_type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await message.reply_text("<b>এই কমান্ডটি গ্রুপে ব্যবহার করুন...</b>")
    try:
        log = int(message.text.split(" ", 1)[1])
    except IndexError:
        return await message.reply_text("<b><u>অবৈধ ফরম্যাট!!</u>\n\nএভাবে ব্যবহার করুন - `/set_log_channel -100xxxxxxxx`</b>")
    except ValueError:
        return await message.reply_text('<b>নিশ্চিত করুন আইডিটি একটি পূর্ণসংখ্যা...</b>')
    try:
        t = await client.send_message(chat_id=log, text="<b>হ্যালো, কেমন আছেন!!</b>")
        await asyncio.sleep(3)
        await t.delete()
    except Exception as e:
        return await message.reply_text(f'<b><u>😐 নিশ্চিত করুন এই বটটি সেই চ্যানেলে অ্যাডমিন...</u>\n\n💔 ত্রুটি - <code>{e}</code></b>')
    await save_group_settings(grp_id, 'log', log)
    await message.reply_text(f"<b>✅ {title}-এর জন্য আপনার লগ চ্যানেল সফলভাবে সেট করা হয়েছে\n\nআইডি - `{log}`</b>", link_preview_options=LinkPreviewOptions(is_disabled=True))
    user_id = message.from_user.id
    user_info = f"@{message.from_user.username}" if message.from_user.username else f"{message.from_user.mention}"
    link = (await client.get_chat(message.chat.id)).invite_link
    grp_link = f"[{message.chat.title}]({link})"
    log_message = f"#New_Log_Channel_Set\n\nনাম - {user_info}\n\nআইডি - `{user_id}`\n\nলগ চ্যানেল আইডি - `{log}`\nগ্রুপ লিংক - `{grp_link}`\n\nগ্রুপ আইডি : `{grp_id}`"
    await client.send_message(LOG_CHANNEL, log_message, link_preview_options=LinkPreviewOptions(is_disabled=True)) 


@Client.on_message(filters.command('set_time'))
async def set_time(client, message):
    chat_type = message.chat.type
    if chat_type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await message.reply_text("<b>এই কমান্ডটি গ্রুপে ব্যবহার করুন...</b>")       
    grp_id = message.chat.id
    title = message.chat.title
    invite_link = await client.export_chat_invite_link(grp_id)
    if not await is_check_admin(client, grp_id, message.from_user.id):
        return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
    try:
        time = int(message.text.split(" ", 1)[1])
    except Exception:
        return await message.reply_text("<b>কমান্ড অসম্পূর্ণ\n\nএই কমান্ডটি এভাবে ব্যবহার করুন - <code>/set_time 600</code> [ সময় সেকেন্ডে হতে হবে ]</b>")   
    await save_group_settings(grp_id, 'verify_time', time)
    await message.reply_text(f"<b>✅️ {title}-এর জন্য 2য় যাচাইয়ের সময় সফলভাবে সেট করা হয়েছে\n\nসময় - <code>{time}</code></b>")
    await client.send_message(LOG_CHANNEL, f"#Set_2nd_Verify_Time\n\nগ্রুপের নাম : {title}\n\nগ্রুপ আইডি : {grp_id}\n\nইনভাইট লিংক : {invite_link}\n\nআপডেট করেছেন : {message.from_user.username}")
@Client.on_message(filters.command('set_time_2'))
async def set_time_2(client, message):
    chat_type = message.chat.type
    if chat_type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await message.reply_text("<b>এই কমান্ডটি গ্রুপে ব্যবহার করুন...</b>")       
    grp_id = message.chat.id
    title = message.chat.title
    invite_link = await client.export_chat_invite_link(grp_id)
    if not await is_check_admin(client, grp_id, message.from_user.id):
        return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
    try:
        time = int(message.text.split(" ", 1)[1])
    except Exception:
        return await message.reply_text("<b>কমান্ড অসম্পূর্ণ\n\nএই কমান্ডটি এভাবে ব্যবহার করুন - <code>/set_time 3600</code> [ সময় সেকেন্ডে হতে হবে ]</b>")   
    await save_group_settings(grp_id, 'third_verify_time', time)
    await message.reply_text(f"<b>✅️ {title}-এর জন্য 3য় যাচাইয়ের সময় সফলভাবে সেট করা হয়েছে\n\nসময় - <code>{time}</code></b>")
    await client.send_message(LOG_CHANNEL, f"#Set_3rd_Verify_Time\n\nগ্রুপের নাম : {title}\n\nগ্রুপ আইডি : {grp_id}\n\nইনভাইট লিংক : {invite_link}\n\nআপডেট করেছেন : {message.from_user.username}")


@Client.on_message(filters.command('details'))
async def all_settings(client, message):
    if message.chat.type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        return await message.reply_text("<b>এই কমান্ডটি গ্রুপে ব্যবহার করুন...</b>")
    grp_id = message.chat.id
    title = message.chat.title
    if not await is_check_admin(client, grp_id, message.from_user.id):
        return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
    try:
        settings = await get_settings(grp_id)
    except Exception as e:
        return await message.reply_text(f"<b>⚠️ সেটিংস আনতে ত্রুটি:</b>\n<code>{e}</code>")
    text = generate_settings_text(settings, title)
    btn = [
        [InlineKeyboardButton("♻️ সেটিংস রিসেট করুন", callback_data=f"reset_group_{grp_id}")],
        [InlineKeyboardButton("🚫 বন্ধ করুন", callback_data="close_data", style=enums.ButtonStyle.DANGER)]
    ]
    dlt = await message.reply_text(text, reply_markup=InlineKeyboardMarkup(btn), link_preview_options=LinkPreviewOptions(is_disabled=True))
    await asyncio.sleep(300)
    await dlt.delete()

@Client.on_callback_query(filters.regex(r"^reset_group_(\-\d+)$"))
async def reset_group_callback(client, callback_query):
    grp_id = int(callback_query.matches[0].group(1))
    user_id = callback_query.from_user.id
    if not await is_check_admin(client, grp_id, user_id):
        return await callback_query.answer(script.NT_ADMIN_ALRT_TXT, show_alert=True)
    await callback_query.answer("♻️ সেটিংস রিসেট করা হচ্ছে...")
    defaults = {
        'shortner': SHORTENER_WEBSITE,
        'api': SHORTENER_API,
        'shortner_two': SHORTENER_WEBSITE2,
        'api_two': SHORTENER_API2,
        'shortner_three': SHORTENER_WEBSITE3,
        'api_three': SHORTENER_API3,
        'custom_shortner': False,
        'custom_shortner_two': False,
        'custom_shortner_three': False,
        'verify_time': TWO_VERIFY_GAP,
        'third_verify_time': THREE_VERIFY_GAP,
        'template': IMDB_TEMPLATE,
        'tutorial': TUTORIAL,
        'tutorial_2': TUTORIAL_2,
        'tutorial_3': TUTORIAL_3,
        'caption': CUSTOM_FILE_CAPTION,
        'log': LOG_CHANNEL,
        'is_verify': IS_VERIFY,
        'fsub': AUTH_CHANNELS
    }
    current = await get_settings(grp_id)
    if current == defaults:
        return await callback_query.answer("✅ সেটিংস ইতিমধ্যে ডিফল্ট আছে।", show_alert=True)
    for key, value in defaults.items():
        await save_group_settings(grp_id, key, value)
    updated = await get_settings(grp_id)
    title = callback_query.message.chat.title
    text = generate_settings_text(updated, title, reset_done=True)
    buttons = [
        [InlineKeyboardButton("♻️ সেটিংস রিসেট করুন", callback_data=f"reset_group_{grp_id}")],
        [InlineKeyboardButton("🚫 বন্ধ করুন", callback_data="close_data", style=enums.ButtonStyle.DANGER)]
    ]
    await callback_query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(buttons), link_preview_options=LinkPreviewOptions(is_disabled=True))

@Client.on_message(filters.command("verify") & filters.user(ADMINS))
async def verify(client, message):
    try:
        chat_type = message.chat.type
        if chat_type == enums.ChatType.PRIVATE:
            return await message.reply_text("এই কমান্ডটি শুধু গ্রুপে কাজ করে!")
        if chat_type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
            grpid = message.chat.id
            command_text = message.text.split(' ')[1] if len(message.text.split(' ')) > 1 else None
            if command_text == "off":
                await save_group_settings(grpid, 'is_verify', False)
                return await message.reply_text("✓ যাচাই সফলভাবে বন্ধ করা হয়েছে।")
            elif command_text == "on":
                await save_group_settings(grpid, 'is_verify', True)
                return await message.reply_text("✗ যাচাই সফলভাবে চালু করা হয়েছে।")
            else:
                return await message.reply_text("হ্যালো, যাচাই চালু করতে <code>/verify on</code> ব্যবহার করুন এবং যাচাই বন্ধ করতে <code>/verify off</code> ব্যবহার করুন।")
    except Exception as e:
        logger.error("Error: %s", e)
        await message.reply_text(f"ত্রুটি: {e}")

@Client.on_message(filters.command('set_fsub'))
async def set_fsub(client, message):
    try:
        userid = message.from_user.id if message.from_user else None
        if not userid:
            return await message.reply("<b>আপনি বেনামী অ্যাডমিন, আপনি এই কমান্ডটি ব্যবহার করতে পারবেন না !</b>")
        if message.chat.type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
            return await message.reply_text("এই কমান্ডটি শুধু গ্রুপে ব্যবহার করা যাবে")
        grp_id = message.chat.id
        title = message.chat.title
        if not await is_check_admin(client, grp_id, userid):
            return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            return await message.reply_text(
                "কমান্ড অসম্পূর্ণ!\n\n"
                "স্পেস দিয়ে আলাদা করে একাধিক চ্যানেল যোগ করা যাবে। যেমন: /set_fsub আইডি1 আইডি2 আইডি3\n"
            )
        option = args[1].strip()
        try:
            fsub_ids = [int(x) for x in option.split()]
        except ValueError:
            return await message.reply_text('নিশ্চিত করুন সব আইডি পূর্ণসংখ্যা।')
        if len(fsub_ids) > 5:
            return await message.reply_text("সর্বোচ্চ 5টি চ্যানেল অনুমোদিত।")
        channels = "চ্যানেলসমূহ:\n"
        channel_titles = []
        for id in fsub_ids:
            try:
                chat = await client.get_chat(id)
            except Exception as e:
                return await message.reply_text(
                    f"{id} অবৈধ!\nনিশ্চিত করুন এই বটটি সেই চ্যানেলে অ্যাডমিন।\n\nত্রুটি - {e}"
                )
            if chat.type != enums.ChatType.CHANNEL:
                return await message.reply_text(f"{id} কোনো চ্যানেল নয়।")
            channel_titles.append(f"{chat.title} (`{id}`)")
            channels += f'{chat.title}\n'
        await save_group_settings(grp_id, 'fsub', fsub_ids)
        await message.reply_text(f"{title}-এর জন্য ফোর্স-সাব চ্যানেল সফলভাবে সেট করা হয়েছে\n\n{channels}")
        mention = message.from_user.mention if message.from_user else "Unknown"
        await client.send_message(
            LOG_CHANNEL,
            f"#Fsub_Channel_set\n\n"
            f"ব্যবহারকারী - {mention} {title}-এর জন্য ফোর্স চ্যানেল সেট করেছেন:\n\n"
            f"ফোর্স-সাব চ্যানেল:\n" + '\n'.join(channel_titles)
        )
    except Exception as e:
        err_text = f"⚠️ Error in set_fSub :\n{e}"
        logger.error(err_text)
        await client.send_message(LOG_CHANNEL, err_text)

@Client.on_message(filters.private & filters.command("resetallgroup") & filters.user(ADMINS))
async def reset_all_settings(client, message):
    try:
        reset_count = await db.dreamx_reset_settings()
        temp.SETTINGS.clear()
        await message.reply_text(
            f"<b><code>{reset_count}</code>টি গ্রুপের সেটিংস সফলভাবে মুছে ফেলা হয়েছে। ডিফল্ট মান ব্যবহার করা হবে ✅</b>"
        )
    except Exception as e:
        logger.error("reset_all_settings: %s", e)
        await message.reply_text(
            "<b>🚫 গ্রুপ সেটিংস রিসেট করার সময় একটি ত্রুটি ঘটেছে।\nঅনুগ্রহ করে পরে আবার চেষ্টা করুন।</b>"
        )

@Client.on_message(filters.command("trial_reset"))
async def reset_trial(client, message):
    user_id = message.from_user.id
    if user_id not in ADMINS:
        await message.reply("এই কমান্ডটি ব্যবহার করার কোনো অনুমতি আপনার নেই।")
        return
    try:
        if len(message.command) > 1:
            target_user_id = int(message.command[1])
            updated_count = await db.reset_free_trial(target_user_id)
            message_text = f"ব্যবহারকারী {target_user_id}-এর ফ্রি ট্রায়াল সফলভাবে রিসেট করা হয়েছে।" if updated_count else f"ব্যবহারকারী {target_user_id} পাওয়া যায়নি অথবা এখনো ফ্রি ট্রায়াল নেননি।"
        else:
            updated_count = await db.reset_free_trial()
            message_text = f"{updated_count} জন ব্যবহারকারীর ফ্রি ট্রায়াল সফলভাবে রিসেট করা হয়েছে।"
        await message.reply_text(message_text)
    except Exception as e:
        await message.reply_text(f"একটি ত্রুটি ঘটেছে: {e}")


@Client.on_message(filters.command('remove_fsub'))
async def remove_fsub(client, message):
    try:
        user = message.from_user
        if not user:
            return await message.reply("আপনি বেনামী অ্যাডমিন — আপনি এই কমান্ডটি ব্যবহার করতে পারবেন না!")
        if message.chat.type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
            return await message.reply_text("এই কমান্ডটি শুধু গ্রুপে ব্যবহার করা যাবে।")
        grp_id = message.chat.id
        title = message.chat.title
        if not await is_check_admin(client, grp_id, user.id):
            return await message.reply_text(script.NT_ADMIN_ALRT_TXT)
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            return await message.reply_text(
                "ব্যবহার:\n"
                "• /remove_fsub all → সব ফোর্স-সাব চ্যানেল সরান\n"
                "• /remove_fsub আইডি1 আইডি2 ... → নির্দিষ্ট চ্যানেল আইডি সরান"
            )
        option = args[1].strip()
        settings = await get_settings(grp_id)
        cr_fsubs = settings.get("fsub", []) if settings else []
        if not cr_fsubs:
            return await message.reply_text("এই গ্রুপের জন্য কোনো ফোর্স-সাব চ্যানেল সেট করা নেই।")
        if option.lower() == "all":
            await save_group_settings(grp_id, 'fsub', [])
            await message.reply_text(f"✅ {title}-এর সব ফোর্স-সাব চ্যানেল সরানো হয়েছে")
            return await client.send_message(
                LOG_CHANNEL,
                f"#fsub_removed\n\n👤 {user.mention} {title}-এর সব ফোর্স-সাব চ্যানেল সরিয়েছেন।"
            )
        try:
            remove_ids = [int(x) for x in option.split()]
        except ValueError:
            return await message.reply_text("নিশ্চিত করুন সব আইডি বৈধ পূর্ণসংখ্যা।")

        new_fsubs = [cid for cid in cr_fsubs if cid not in remove_ids]
        r_id = [cid for cid in cr_fsubs if cid in remove_ids]
        if not r_id:
            return await message.reply_text("প্রদত্ত কোনো আইডিই বর্তমান ফোর্স-সাব তালিকায় পাওয়া যায়নি।")
        await save_group_settings(grp_id, 'fsub', new_fsubs)
        r_t = []
        for cid in r_id:
            try:
                chat = await client.get_chat(cid)
                r_t.append(f"• {chat.title} ({cid})")
            except Exception:
                r_t.append(f"• অজানা ({cid})")

        await message.reply_text(
            f"✅ {title} থেকে {len(r_id)}টি ফোর্স-সাব চ্যানেল সরানো হয়েছে:\n" +
            "\n".join(r_t)
        )
        await client.send_message(
            LOG_CHANNEL,
            f"#fsub_channel_removed\n\n👤 {user.mention} {title} থেকে ফোর্স-সাব চ্যানেল সরিয়েছেন:\n" +
            "\n".join(r_t)
        )
    except Exception as e:
        logger.error("remove_fsub: %s", e)
        await message.reply_text(f"⚠️ একটি ত্রুটি ঘটেছে: {e}")

@Client.on_message(filters.command('clean_groups') & filters.user(ADMINS))
async def clean_groups_handler(client, message):
    msg = await message.reply('গ্রুপ পরিষ্কার করা হচ্ছে... এতে কিছুক্ষণ সময় লাগতে পারে।')
    deleted_count = 0
    total_groups = await db.total_chat_count()
    processed = 0
    batch_size = 100
    chats = await db.get_all_chats()
    async for chat in chats:
        try:
            processed += 1
            chat_id = chat['id']
            try:
                await client.get_chat_member(chat_id, client.me.id)
            except FloodWait as e:
                await asyncio.sleep(e.value)
                try:
                    await client.get_chat_member(chat_id, client.me.id)
                except (UserNotParticipant, PeerIdInvalid, ChannelInvalid):
                    await db.delete_chat(chat_id)
                    deleted_count += 1
                except Exception:
                    pass
            except (UserNotParticipant, PeerIdInvalid, ChannelInvalid):
                await db.delete_chat(chat_id)
                deleted_count += 1
            except Exception as e:
                logger.error("Error checking chat %s: %s", chat_id, e)
                pass
            if processed % batch_size == 0:
                try:
                    await msg.edit(f'অগ্রগতি: {processed}/{total_groups}\nমুছে ফেলা হয়েছে: {deleted_count}')
                    await asyncio.sleep(2)
                except FloodWait as e:
                    await asyncio.sleep(e.value)
                    await msg.edit(f'অগ্রগতি: {processed}/{total_groups}\nমুছে ফেলা হয়েছে: {deleted_count}')
        except Exception as e:
            logger.error("Error in clean_groups loop: %s", e)
    await msg.edit(f'**গ্রুপ পরিষ্কার সম্পন্ন**\n\nমোট প্রসেস হয়েছে: {processed}\nমুছে ফেলা হয়েছে: {deleted_count}')
