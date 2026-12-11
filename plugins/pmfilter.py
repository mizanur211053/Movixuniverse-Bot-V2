import logging
from utils import safe_channel_send, valid_channel_id, LimitedDict, get_random_mix_id, get_size, is_subscribed, is_req_subscribed, group_setting_buttons, get_poster, get_posterx, temp, get_settings, save_group_settings, get_cap, imdb, is_check_admin, extract_request_content, clean_filename, generate_season_variations, clean_search_text, get_settings_text
from rapidfuzz import process
from movixuniverse.util.file_properties import get_name, get_hash
from urllib.parse import quote_plus

from database.ia_filterdb import Media, Media2, get_search_results, get_bad_files
from database.config_db import mdb
from pyrogram.errors import MessageIdInvalid, UserIsBlocked, MessageNotModified, PeerIdInvalid, MessageDeleteForbidden
from pyrogram import Client, filters, enums
from pyrogram.types import LinkPreviewOptions, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, InputMediaPhoto
from info import (
    ADMINS, AUTH_CHANNELS, AUTH_REQ_CHANNELS, BIN_CHANNEL, DELETE_TIME,
    EMOJI_MODE, GRP_LNK, LANDSCAPE_POSTER, LANGUAGES, LOG_CHANNEL, MAX_B_TN, MSG_ALRT,
    MULTIPLE_DB, NO_RESULTS_MSG, OWNER_LNK, OWNER_UPI_ID, PICS, PICS_URL, QR_CODE, QUALITIES,
    REACTIONS, REQST_CHANNEL, SEASONS, STAR_PREMIUM_PLANS, SUBSCRIPTION, SUPPORT_CHAT_ID,
    TMDB_ON_SEARCH, TMDB_POSTER, ULTRA_FAST_MODE, UPDATE_CHNL_LNK, URL,
    TZ
)
from Script import script
from .premium_ui import (start_buttons, premium_table_buttons,
                         premium_page_buttons, plan_detail_text,
                         plan_detail_buttons, PLANS_BY_DAYS)
from pyrogram.errors.exceptions.bad_request_400 import MediaEmpty, PhotoInvalidDimensions, WebpageMediaEmpty
from database.refer import referdb
from database.users_chats_db import db
import asyncio
import re
import math
import random
from datetime import datetime, timedelta
lock = asyncio.Lock()

logger = logging.getLogger(__name__)

BUTTONS = LimitedDict(maxsize=200)
FRESH = LimitedDict(maxsize=200)
REQBTN = LimitedDict(maxsize=200)

REMOVES_WORDS = {"in", "upload", "series", "full", "horror", "thriller", "mystery", "print", "file"}
SEARCH_CLEAN_REGEX = re.compile(
    r"\b(pl(i|e)*?(s|z+|ease|se|ese|(e+)s(e)?)|((send|snd|giv(e)?|gib)(\sme)?)|movie(s)?|new|latest|bro|bruh|broh|helo|that|find|dubbed|link|venum|iruka|pannunga|pannungga|anuppunga|anupunga|anuppungga|anupungga|film|undo|kitti|kitty|tharu|kittumo|kittum|movie|any(one)|with\ssubtitle(s)?)\b",
    re.IGNORECASE
)
PREFIX_COMMAND_REGEX = re.compile(r"^[\/,!.\U0001F600-\U000E007F]")

@Client.on_message(filters.group & filters.text & filters.incoming & ~filters.regex(r"^/") )
async def give_filter(client, message):
    if not message.from_user:
        return
    if EMOJI_MODE:
        try:
            asyncio.create_task(message.react(emoji=random.choice(REACTIONS), big=True))
        except Exception:
            asyncio.create_task(message.react(emoji="⚡️"))
            pass
    asyncio.create_task(mdb.update_top_messages(message.from_user.id, message.text))
    if message.chat.id != SUPPORT_CHAT_ID:
        settings = await get_settings(message.chat.id)
        try:
            if settings['auto_ffilter']:
                if re.search(r'https?://\S+|www\.\S+|t\.me/\S+', message.text):
                    if await is_check_admin(client, message.chat.id, message.from_user.id):
                        return
                    return await message.delete()
                await auto_filter(client, message)
        except KeyError:
            await save_group_settings(message.chat.id, 'auto_ffilter', True)
            settings = await get_settings(message.chat.id)
            if settings['auto_ffilter']:
                await auto_filter(client, message) 
        except Exception as e:
            logger.exception("Error in auto filter: %s", e)
            pass
    else:
        search = message.text
        _, _, total_results = await get_search_results(chat_id=message.chat.id, query=search.lower(), offset=0, filter=True)
        if total_results == 0:
            return
        await message.reply_text(
            script.ALREADY_AVAILABLE_TXT.format(message.from_user.mention, total_results, search),
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("🔍 এখানে জয়েন করে সার্চ করুন 🔎", url=GRP_LNK)]])
        )


@Client.on_message(filters.private & filters.text & filters.incoming & ~filters.regex(r"^/") & ~filters.regex(r"(https?://)?(t\.me|telegram\.me|telegram\.dog)/"))
async def pm_text(client, message):
    bot_id = temp.ME
    content = message.text
    user = message.from_user.first_name
    user_id = message.from_user.id
    if EMOJI_MODE:
        try:
            asyncio.create_task(message.react(emoji=random.choice(REACTIONS), big=True))
        except Exception:
            asyncio.create_task(message.react(emoji="⚡️"))
            pass
    if content.startswith(("#")):
        return
    try:
        asyncio.create_task(mdb.update_top_messages(user_id, content))
        pm_search = await db.pm_search_status(bot_id)
        if pm_search:
            await auto_filter(client, message)
        else:
            await message.reply_text(
                text=script.PM_SEARCH_DISABLED_TXT.format(user),
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📝 এখানে রিকোয়েস্ট করুন ", url=GRP_LNK)]])
            )
            await safe_channel_send(
                client, LOG_CHANNEL,
                text=script.PM_LOG_TXT.format(user, user_id, content)
            )
    except Exception:
        pass


@Client.on_callback_query(filters.regex(r"^reffff"))
async def refercall(client, query):
    btn = [[
        InlineKeyboardButton(
            'ইনভাইট লিংক', url=f'https://telegram.me/share/url?url=https://t.me/{client.me.username}?start=reff_{query.from_user.id}&text=Hello%21%20Experience%20a%20bot%20that%20offers%20a%20vast%20library%20of%20unlimited%20movies%20and%20series.%20%F0%9F%98%83'),
        InlineKeyboardButton(
            f'⏳ {await referdb.get_refer_points(query.from_user.id)}', callback_data='ref_point'),
        InlineKeyboardButton('ফিরে যান', callback_data='start')
    ]]
    reply_markup = InlineKeyboardMarkup(btn)
    try:
        await client.edit_message_media(
            query.message.chat.id,
            query.message.id,
            InputMediaPhoto("https://graph.org/file/1a2e64aee3d4d10edd930.jpg")
        )
    except Exception:    
        pass
    await query.message.edit_text(
        text=script.REFER_TXT.format(client.me.username, query.from_user.id),
        reply_markup=reply_markup,
        parse_mode=enums.ParseMode.HTML
    )
    await query.answer()

@Client.on_callback_query(filters.regex(r"^next"))
async def next_page(client, query):
    try:
        await query.answer()
    except Exception:
        pass
    ident, req, key, offset = query.data.split("_")
    curr_time = datetime.now(TZ).time()
    try:
        if int(req) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass
    try:
        offset = int(offset)
    except Exception:
        offset = 0
    if BUTTONS.get(key) is not None:
        search = BUTTONS.get(key)
    else:
        search = FRESH.get(key)
    if not search:
        await query.answer(script.OLD_ALRT_TXT.format(query.from_user.first_name), show_alert=True)
        return
    files, n_offset, total = await get_search_results(query.message.chat.id, search, offset=offset, filter=True)
    try:
        n_offset = int(n_offset)
    except Exception:
        n_offset = 0

    if not files:
        return
    temp.GETALL[key] = files
    settings = await get_settings(query.message.chat.id)
    if settings.get('button'):
        btn = [
            [
                InlineKeyboardButton(text=f"🔗 {get_size(file.file_size)} ≽ " + clean_filename(
                    file.file_name), callback_data=f'file#{file.file_id}'),
            ]
            for file in files
        ]
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                       InlineKeyboardButton(
                           "ভাষা", callback_data=f"languages#{req}#{key}"),
                       InlineKeyboardButton(
                           "সিজন",  callback_data=f"seasons#{req}#{key}")
                   ]
                   )
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
                       InlineKeyboardButton(
                           "সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)

                   ]
                   )

    else:
        btn = []
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                       InlineKeyboardButton(
                           "ভাষা", callback_data=f"languages#{req}#{key}"),
                       InlineKeyboardButton(
                           "সিজন",  callback_data=f"seasons#{req}#{key}")
                   ]
                   )
        btn.insert(0, [
            InlineKeyboardButton(
                "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
            InlineKeyboardButton("সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)
        ])
    if ULTRA_FAST_MODE:
        if 0 < offset <= 10:
            off_set = 0
        elif offset == 0:
            off_set = None
        else:
            off_set = offset - 10
        if n_offset == 0:
            btn.append(
                [InlineKeyboardButton("⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"), InlineKeyboardButton(f"{math.ceil(int(offset)/10)+1}", callback_data="pages")]
            )
        elif off_set is None:
            btn.append([InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(f"{math.ceil(int(offset)/10)+1}", callback_data="pages"), InlineKeyboardButton("পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")])
        else:
            btn.append(
                [
                    InlineKeyboardButton("⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"),
                    InlineKeyboardButton(f"{math.ceil(int(offset)/10)+1}", callback_data="pages"),
                    InlineKeyboardButton("পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")
                ],
            )
    else:
        try:
            if settings['max_btn']:
                if 0 < offset <= 10:
                    off_set = 0
                elif offset == 0:
                    off_set = None
                else:
                    off_set = offset - 10
                if n_offset == 0:
                    btn.append([InlineKeyboardButton("⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"), InlineKeyboardButton(
                        f"{math.ceil(int(offset)/10)+1} / {math.ceil(total/10)}", callback_data="pages")])
                elif off_set is None:
                    btn.append([InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        f"{math.ceil(int(offset)/10)+1} / {math.ceil(total/10)}", callback_data="pages"), InlineKeyboardButton("পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")])
                else:
                    btn.append(
                        [
                            InlineKeyboardButton(
                                "⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"),
                            InlineKeyboardButton(
                                f"{math.ceil(int(offset)/10)+1} / {math.ceil(total/10)}", callback_data="pages"),
                            InlineKeyboardButton(
                                "পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")
                        ],
                    )
            else:
                if 0 < offset <= int(MAX_B_TN):
                    off_set = 0
                elif offset == 0:
                    off_set = None
                else:
                    off_set = offset - int(MAX_B_TN)
                if n_offset == 0:
                    btn.append([InlineKeyboardButton("⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"), InlineKeyboardButton(
                        f"{math.ceil(int(offset)/int(MAX_B_TN))+1} / {math.ceil(total/int(MAX_B_TN))}", callback_data="pages")])
                elif off_set is None:
                    btn.append([InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        f"{math.ceil(int(offset)/int(MAX_B_TN))+1} / {math.ceil(total/int(MAX_B_TN))}", callback_data="pages"), InlineKeyboardButton("পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")])
                else:
                    btn.append(
                        [
                            InlineKeyboardButton(
                                "⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"),
                            InlineKeyboardButton(
                                f"{math.ceil(int(offset)/int(MAX_B_TN))+1} / {math.ceil(total/int(MAX_B_TN))}", callback_data="pages"),
                            InlineKeyboardButton(
                                "পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")
                        ],
                    )
        except KeyError:
            await save_group_settings(query.message.chat.id, 'max_btn', True)
            if 0 < offset <= 10:
                off_set = 0
            elif offset == 0:
                off_set = None
            else:
                off_set = offset - 10
            if n_offset == 0:
                btn.append(
                    [InlineKeyboardButton("⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"), InlineKeyboardButton(
                        f"{math.ceil(int(offset)/10)+1} / {math.ceil(total/10)}", callback_data="pages")]
                )
            elif off_set is None:
                btn.append([InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                    f"{math.ceil(int(offset)/10)+1} / {math.ceil(total/10)}", callback_data="pages"), InlineKeyboardButton("পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")])
            else:
                btn.append(
                    [
                        InlineKeyboardButton(
                            "⋞ পেছনে", callback_data=f"next_{req}_{key}_{off_set}"),
                        InlineKeyboardButton(
                            f"{math.ceil(int(offset)/10)+1} / {math.ceil(total/10)}", callback_data="pages"),
                        InlineKeyboardButton(
                            "পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")
                    ],
                )
    if not settings["button"]:
        cur_time = datetime.now(TZ).time()
        time_difference = timedelta(hours=cur_time.hour, minutes=cur_time.minute, seconds=(cur_time.second+(cur_time.microsecond/1000000))) - \
            timedelta(hours=curr_time.hour, minutes=curr_time.minute, seconds=(
                curr_time.second+(curr_time.microsecond/1000000)))
        remaining_seconds = "{:.2f}".format(time_difference.total_seconds())
        movix_title = clean_search_text(search)
        cap = None
        try:
            if settings['imdb']:
                cap = await get_cap(settings, remaining_seconds, files, query, total, movix_title, offset)
                if query.message.caption:
                    try:
                        await query.message.edit_caption(caption=cap, reply_markup=InlineKeyboardMarkup(btn), parse_mode=enums.ParseMode.HTML)
                    except (MessageNotModified, MessageIdInvalid):
                        pass
                    except Exception as e:
                        logger.exception("Failed to edit caption: %s", e)
                else:
                    try:
                        await query.message.edit_text(text=cap, reply_markup=InlineKeyboardMarkup(btn), link_preview_options=LinkPreviewOptions(is_disabled=True), parse_mode=enums.ParseMode.HTML)
                    except (MessageNotModified, MessageIdInvalid):
                        pass
            else:
                cap = await get_cap(settings, remaining_seconds, files, query, total, movix_title, offset+1)
                await query.message.edit_text(text=cap, reply_markup=InlineKeyboardMarkup(btn), link_preview_options=LinkPreviewOptions(is_disabled=True), parse_mode=enums.ParseMode.HTML)
        except (MessageNotModified, MessageIdInvalid):
            pass
        except Exception as e:
            logger.exception("Failed to send result: %s", e)
    else:
        try:
            await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(btn))
        except (MessageNotModified, MessageIdInvalid):
            pass
    await query.answer()


def _movie_req_button(title, typed, user_id, chat_id, chat_title):
    """রিকোয়েস্ট বাটনের তথ্য সার্ভার-সাইডে রেখে ছোট callback_data তৈরি করে (GETALL-এর মতোই)।"""
    rid = get_random_mix_id()
    while rid in REQBTN:
        rid = get_random_mix_id()
    REQBTN[rid] = {
        "title": title,
        "typed": typed,
        "user": int(user_id or 0),
        "chat_id": chat_id,
        "chat_title": chat_title,
    }
    return InlineKeyboardButton("🎬 রিকোয়েস্ট করুন", callback_data=f"movreq#{rid}")


async def _delete_after(msg, delay):
    await asyncio.sleep(delay)
    try:
        await msg.delete()
    except Exception:
        pass


@Client.on_callback_query(filters.regex(r"^movreq"))
async def movie_request_cb(client, query):
    if query.data == "movreq_done":
        return await query.answer("✅ আপনার রিকোয়েস্ট আগেই জমা হয়েছে।", show_alert=True)
    try:
        _, rid = query.data.split("#", 1)
    except ValueError:
        return await query.answer("⚠️ বাটনটি কাজ করছে না, আবার সার্চ করে চেষ্টা করুন।", show_alert=True)
    data = REQBTN.get(rid)
    if not data:
        return await query.answer("⌛ এই বাটনের মেয়াদ শেষ হয়ে গেছে। আবার সার্চ করে নতুন করে রিকোয়েস্ট করুন।", show_alert=True)
    if int(data["user"]) not in [query.from_user.id, 0]:
        return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)

    user = query.from_user
    title = data["title"]
    title_key = re.sub(r"\s+", " ", str(title).lower()).strip()
    if await db.has_pending_movie_request(user.id, title_key):
        REQBTN.pop(rid, None)
        return await query.answer("📌 এই মুভির রিকোয়েস্ট আপনার নামে আগেই জমা আছে। আপলোড হলে জানিয়ে দেওয়া হবে।", show_alert=True)

    chat_title = data.get("chat_title")
    source = f"{chat_title} (<code>{data.get('chat_id')}</code>)" if chat_title else "বটের ইনবক্স (PM)"
    req_text = (
        f"<b>📝 ʀᴇǫᴜᴇsᴛ : <u>{title}</u>\n\n"
        f"📚 যিনি রিকোয়েস্ট করেছেন : {user.mention}\n"
        f"📖 রিকোয়েস্টকারীর আইডি : {user.id}\n\n</b>"
    )
    if data.get("typed") and str(data["typed"]).strip().lower() != str(title).strip().lower():
        req_text += f"<b>⌨️ তিনি যা লিখে সার্চ করেছিলেন :</b> <code>{data['typed']}</code>\n"
    req_text += (
        f"<b>💬 যেখান থেকে :</b> {source}\n"
        f"<b>🕐 সময় :</b> {datetime.now(TZ).strftime('%d %b %Y, %I:%M %p')}"
    )
    btn = [[InlineKeyboardButton('অপশন দেখুন', callback_data=f'show_option#{user.id}')]]
    try:
        msg_link = query.message.link
    except Exception:
        msg_link = None
    if msg_link:
        btn[0].insert(0, InlineKeyboardButton('রিকোয়েস্ট দেখুন', url=msg_link))
    markup = InlineKeyboardMarkup(btn)

    # আগে DB-তে রেকর্ড (atomic) — ডবল-ক্লিকে ডুপ্লিকেট যাবে না
    try:
        created = await db.add_movie_request(user.id, title_key, title, data.get("typed"), data.get("chat_id"))
    except Exception:
        logger.exception("Movie request: DB-তে সেভ করা যায়নি")
        created = True
    if not created:
        REQBTN.pop(rid, None)
        return await query.answer("📌 এই মুভির রিকোয়েস্ট আপনার নামে আগেই জমা আছে। আপলোড হলে জানিয়ে দেওয়া হবে।", show_alert=True)

    sent = False
    if REQST_CHANNEL is not None:
        try:
            await client.send_message(chat_id=REQST_CHANNEL, text=req_text, reply_markup=markup)
            sent = True
        except Exception:
            logger.exception("Movie request: REQST_CHANNEL-এ পাঠানো যায়নি, অ্যাডমিনদের কাছে পাঠানো হচ্ছে")
    if not sent:
        for admin in ADMINS:
            try:
                await client.send_message(chat_id=admin, text=req_text, reply_markup=markup)
                sent = True
            except Exception:
                continue
    REQBTN.pop(rid, None)
    if not sent:
        try:
            await db.set_movie_request_status(user.id, title_key, 'failed')
        except Exception:
            pass
        return await query.answer("⚠️ দুঃখিত, রিকোয়েস্ট পাঠাতে সমস্যা হয়েছে। পরে আবার চেষ্টা করুন।", show_alert=True)

    await query.answer("✅ আপনার রিকোয়েস্ট পাঠানো হয়েছে!")
    if query.message.chat.type == enums.ChatType.PRIVATE:
        try:
            await query.message.edit_text(
                f"✅ <b>আপনার রিকোয়েস্ট জমা হয়েছে!</b>\n\n🎬 মুভি : <b>{title}</b>\n\nআপলোড হলে আপনাকে জানিয়ে দেওয়া হবে। ধন্যবাদ! 🙏",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ রিকোয়েস্ট জমা হয়েছে", callback_data="movreq_done")]])
            )
        except Exception:
            pass


@Client.on_callback_query(filters.regex(r"^spol"))
async def advantage_spoll_choker(client, query):
    _, id, user = query.data.split('#')
    try:
        if int(user) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass
    movies = await get_posterx(id, id=True) if TMDB_ON_SEARCH else await get_poster(id, id=True)
    if not movies or not movies.get('title'):
        return await query.answer("⚠️ মুভির তথ্য পাওয়া যায়নি, আবার সার্চ করুন।", show_alert=True)
    movie = movies.get('title')
    movie = re.sub(r"[:-]", " ", movie)
    movie = re.sub(r"\s+", " ", movie).strip()
    await query.answer(script.TOP_ALRT_MSG)
    files, offset, total_results = await get_search_results(query.message.chat.id, movie, offset=0, filter=True)
    if files:
        k = (movie, files, offset, total_results)
        await auto_filter(client, query, k)
    else:
        reqstr1 = query.from_user.id if query.from_user else 0
        reqstr = await client.get_users(reqstr1)
        if NO_RESULTS_MSG:
            try:
                await safe_channel_send(client, BIN_CHANNEL, text=script.NORSLTS.format(reqstr.id, reqstr.mention, movie))
            except Exception as e:
                logger.error("Error In Spol: %s — Make Sure Bot Admin BIN CHANNEL", e)
        orig = query.message.reply_to_message
        typed = orig.text if orig and orig.text else movie
        chat = query.message.chat
        btn = InlineKeyboardMarkup(
            [[_movie_req_button(movie, typed, user, chat.id, chat.title if chat else None)]])
        k = await query.message.edit(script.MVE_NT_FND, reply_markup=btn)
        asyncio.create_task(_delete_after(k, DELETE_TIME))

# Qualities
@Client.on_callback_query(filters.regex(r"^qualities#"))
async def qualities_cb_handler(client: Client, query: CallbackQuery):
    _, req, key = query.data.split("#")
    try:
        if int(req) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass

    search = FRESH.get(key)
    if not search:
        return await query.answer(script.OLD_ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    search = search.replace(' ', '_')

    btn = []
    for i in range(0, len(QUALITIES), 2):
        q1 = QUALITIES[i]
        row = [InlineKeyboardButton(
            text=q1, callback_data=f"fq#{q1.lower()}#{req}#{key}")]
        if i + 1 < len(QUALITIES):
            q2 = QUALITIES[i + 1]
            row.append(InlineKeyboardButton(
                text=q2, callback_data=f"fq#{q2.lower()}#{req}#{key}"))
        btn.append(row)

    btn.insert(0, [
        InlineKeyboardButton(text="⇊ কোয়ালিটি বেছে নিন ⇊", callback_data="ident")
    ])
    btn.append([
        InlineKeyboardButton(text="↭ ফাইলে ফিরে যান ↭",
                             callback_data=f"fq#homepage#{req}#{key}")
    ])

    await query.edit_message_reply_markup(InlineKeyboardMarkup(btn))


@Client.on_callback_query(filters.regex(r"^fq#"))
async def filter_qualities_cb_handler(client: Client, query: CallbackQuery):
    _, qual, req, key = query.data.split("#")
    curr_time = datetime.now(TZ).time()
    search = FRESH.get(key)
    if not search:
        return await query.answer(script.OLD_ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    search = search.replace("_", " ")
    baal = qual in search
    if baal:
        search = search.replace(qual, "")
    else:
        search = search
    chat_id = query.message.chat.id
    message = query.message
    try:
        if int(req) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass
    if qual != "homepage":
        search = f"{search} {qual}"
    BUTTONS[key] = search
    files, offset, total_results = await get_search_results(chat_id, search, offset=0, filter=True)
    if not files:
        await query.answer("🚫 কোনো ফাইল পাওয়া যায়নি 🚫", show_alert=1)
        return
    temp.GETALL[key] = files
    settings = await get_settings(message.chat.id)
    if settings.get('button'):
        btn = [
            [
                InlineKeyboardButton(text=f"🔗 {get_size(file.file_size)} ≽ " + clean_filename(
                    file.file_name), callback_data=f'file#{file.file_id}'),
            ]
            for file in files
        ]
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                       InlineKeyboardButton(
                           "ভাষা", callback_data=f"languages#{req}#{key}"),
                       InlineKeyboardButton(
                           "সিজন",  callback_data=f"seasons#{req}#{key}")
                   ]
                   )
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
                       InlineKeyboardButton(
                           "সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)
                   ])
    else:
        btn = []
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                       InlineKeyboardButton(
                           "ভাষা", callback_data=f"languages#{req}#{key}"),
                       InlineKeyboardButton(
                           "সিজন",  callback_data=f"seasons#{req}#{key}")
                   ]
                   )
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
                       InlineKeyboardButton(
                           "সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)

                   ])
    if offset != "":
        try:
            if settings['max_btn']:
                btn.append(

                    [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")]
                )
            else:
                btn.append(

                    [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        text=f"1/{math.ceil(int(total_results)/int(MAX_B_TN))}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")]
                )
        except KeyError:
            await save_group_settings(query.message.chat.id, 'max_btn', True)
            btn.append(

                [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                    text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")]
            )
    else:
        btn.append(

            [InlineKeyboardButton(
                text="↭ আর কোনো পেজ নেই ↭", callback_data="pages")]
        )
    if not settings["button"]:
        cur_time = datetime.now(TZ).time()
        time_difference = timedelta(hours=cur_time.hour, minutes=cur_time.minute, seconds=(cur_time.second+(cur_time.microsecond/1000000))) - \
            timedelta(hours=curr_time.hour, minutes=curr_time.minute, seconds=(
                curr_time.second+(curr_time.microsecond/1000000)))
        remaining_seconds = "{:.2f}".format(time_difference.total_seconds())
        movix_title = clean_search_text(search)
        cap = await get_cap(settings, remaining_seconds, files, query, total_results, movix_title, offset=1)
        try:
            await query.message.edit_text(text=cap, reply_markup=InlineKeyboardMarkup(btn), link_preview_options=LinkPreviewOptions(is_disabled=True), parse_mode=enums.ParseMode.HTML)
        except (MessageNotModified, MessageIdInvalid):
            pass
    else:
        try:
            await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(btn))
        except (MessageNotModified, MessageIdInvalid):
            pass
    await query.answer()

# languages


@Client.on_callback_query(filters.regex(r"^languages#"))
async def languages_cb_handler(client: Client, query: CallbackQuery):
    _, req, key = query.data.split("#")
    try:
        if int(req) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass

    search = FRESH.get(key)
    if not search:
        return await query.answer(script.OLD_ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    search = search.replace(' ', '_')

    items = list(LANGUAGES.items())
    btn = []

    for i in range(0, len(items), 2):
        name1, code1 = items[i]
        row = [InlineKeyboardButton(
            text=name1, callback_data=f"fl#{code1}#{req}#{key}")]
        if i + 1 < len(items):
            name2, code2 = items[i + 1]
            row.append(InlineKeyboardButton(
                text=name2, callback_data=f"fl#{code2}#{req}#{key}"))
        btn.append(row)

    btn.insert(0, [InlineKeyboardButton(
        text="⇊ ভাষা বেছে নিন ⇊", callback_data="ident")])
    btn.append([InlineKeyboardButton(text="↭ ফাইলে ফিরে যান ↭",
               callback_data=f"fl#homepage#{req}#{key}")])

    await query.edit_message_reply_markup(InlineKeyboardMarkup(btn))


@Client.on_callback_query(filters.regex(r"^fl#"))
async def filter_languages_cb_handler(client: Client, query: CallbackQuery):
    _, lang, req, key = query.data.split("#")
    curr_time = datetime.now(TZ).time()
    search = FRESH.get(key)
    if not search:
        return await query.answer(script.OLD_ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    search = search.replace("_", " ")
    baal = lang in search
    if baal:
        search = search.replace(lang, "")
    else:
        search = search
    chat_id = query.message.chat.id
    message = query.message
    try:
        if int(req) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass
    if lang != "homepage":
        search = f"{search} {lang}"
    BUTTONS[key] = search
    files, offset, total_results = await get_search_results(chat_id, search, offset=0, filter=True)
    if not files:
        await query.answer("🚫 কোনো ফাইল পাওয়া যায়নি 🚫", show_alert=1)
        return
    temp.GETALL[key] = files
    settings = await get_settings(message.chat.id)
    if settings.get('button'):
        btn = [
            [
                InlineKeyboardButton(text=f"🔗 {get_size(file.file_size)} ≽ " + clean_filename(
                    file.file_name), callback_data=f'file#{file.file_id}'),
            ]
            for file in files
        ]
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                       InlineKeyboardButton(
                           "ভাষা", callback_data=f"languages#{req}#{key}"),
                       InlineKeyboardButton(
                           "সিজন",  callback_data=f"seasons#{req}#{key}")
                   ]
                   )
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
                       InlineKeyboardButton(
                           "সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)
                   ]
                   )
    else:
        btn = []
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                       InlineKeyboardButton(
                           "ভাষা", callback_data=f"languages#{req}#{key}"),
                       InlineKeyboardButton(
                           "সিজন",  callback_data=f"seasons#{req}#{key}")
                   ])
        btn.insert(0,
                   [
                       InlineKeyboardButton(
                           "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
                       InlineKeyboardButton(
                           "সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)
                   ])
    if offset != "":
        try:
            if settings['max_btn']:
                btn.append(
                    [
                        InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                            text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")
                    ])
            else:
                btn.append(
                    [
                        InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                            text=f"1/{math.ceil(int(total_results)/int(MAX_B_TN))}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")
                    ])
        except KeyError:
            await save_group_settings(query.message.chat.id, 'max_btn', True)
            btn.append(
                [
                    InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")
                ])
    else:
        btn.append([InlineKeyboardButton(
            text="↭ আর কোনো পেজ নেই ↭", callback_data="pages")])
    if not settings["button"]:
        cur_time = datetime.now(TZ).time()
        time_difference = timedelta(hours=cur_time.hour, minutes=cur_time.minute, seconds=(cur_time.second+(cur_time.microsecond/1000000))) - \
            timedelta(hours=curr_time.hour, minutes=curr_time.minute, seconds=(
                curr_time.second+(curr_time.microsecond/1000000)))
        remaining_seconds = "{:.2f}".format(time_difference.total_seconds())
        movix_title = clean_search_text(search)
        cap = await get_cap(settings, remaining_seconds, files, query, total_results, movix_title, offset=1)
        try:
            await query.message.edit_text(text=cap, reply_markup=InlineKeyboardMarkup(btn), link_preview_options=LinkPreviewOptions(is_disabled=True), parse_mode=enums.ParseMode.HTML)
        except (MessageNotModified, MessageIdInvalid):
            pass
    else:
        try:
            await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(btn))
        except (MessageNotModified, MessageIdInvalid):
            pass
    await query.answer()


@Client.on_callback_query(filters.regex(r"^seasons#"))
async def seasons_cb_handler(client: Client, query: CallbackQuery):
    _, req, key = query.data.split("#")
    try:
        if int(req) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass
    if not FRESH.get(key):
        return await query.answer(script.OLD_ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    offset = 0
    btn: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(SEASONS) - 1, 2):
        btn.append([
            InlineKeyboardButton(
                f"সিজন {SEASONS[i][1:]}", callback_data=f"fs#{SEASONS[i].lower()}#{req}#{key}"),
            InlineKeyboardButton(
                f"সিজন {SEASONS[i+1][1:]}", callback_data=f"fs#{SEASONS[i+1].lower()}#{req}#{key}")
        ])

    btn.insert(
        0,
        [InlineKeyboardButton("⇊ সিজন বেছে নিন ⇊", callback_data="ident")],
    )
    btn.append([InlineKeyboardButton(text="↭ ফাইলে ফিরে যান ↭",
               callback_data=f"next_{req}_{key}_{offset}")])
    await query.edit_message_reply_markup(InlineKeyboardMarkup(btn))
    await query.answer()


@Client.on_callback_query(filters.regex(r"^fs#"))
async def filter_seasons_cb_handler(client: Client, query: CallbackQuery):
    start_t = datetime.now(TZ)
    _, season_tag, req, key = query.data.split("#")
    search = FRESH.get(key)
    if not search:
        return await query.answer(script.OLD_ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    search = search.replace("_", " ")
    season_tag = season_tag.lower()
    if season_tag == "homepage":
        search_final = search
        query_input = search_final
    else:
        season_number = int(season_tag[1:])
        query_input = generate_season_variations(search, season_number)
        search_final = query_input[0] if query_input else search

    BUTTONS[key] = search_final
    try:
        if int(req) not in [query.from_user.id, 0]:
            return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
    except Exception:
        pass

    chat_id = query.message.chat.id
    files, n_offset, total_results = await get_search_results(chat_id, query_input, offset=0, filter=True)
    if not files:
        BUTTONS[key] = None
        return await query.answer("🚫 কোনো ফাইল পাওয়া যায়নি 🚫", show_alert=True)

    temp.GETALL[key] = files
    settings = await get_settings(chat_id)
    btn: list[list[InlineKeyboardButton]] = []
    if settings.get("button"):
        btn.extend(
            [
                [
                    InlineKeyboardButton(
                        f"🔗 {get_size(f.file_size)} ≽ " +
                        clean_filename(f.file_name),
                        callback_data=f"file#{f.file_id}",
                    )
                ]
                for f in files
            ]
        )
    btn.insert(
        0,
        [
            InlineKeyboardButton("কোয়ালিটি", callback_data=f"qualities#{req}#{key}"),
            InlineKeyboardButton("ভাষা", callback_data=f"languages#{req}#{key}"),
            InlineKeyboardButton("সিজন", callback_data=f"seasons#{req}#{key}"),
        ],
    )
    btn.insert(
        0,
        [
            InlineKeyboardButton(
                "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
            InlineKeyboardButton("সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS),
        ],
    )
    if n_offset != "":
        try:
            if settings['max_btn']:
                btn.append(
                    [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")]
                )

            else:
                btn.append(
                    [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        text=f"1/{math.ceil(int(total_results)/int(MAX_B_TN))}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")]
                )
        except KeyError:
            await save_group_settings(query.message.chat.id, 'max_btn', True)
            btn.append(
                [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                    text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{n_offset}")]
            )
    else:
        n_offset = 0
        btn.append(
            [InlineKeyboardButton(
                "↭  আর কোনো পেজ নেই ↭", callback_data="pages")]
        )
    if not settings.get("button"):
        time_difference = datetime.now(TZ) - start_t
        remaining_seconds = f"{time_difference.total_seconds():.2f}"
        movix_title = clean_search_text(search_final)
        cap = await get_cap(settings, remaining_seconds, files, query, total_results, movix_title, offset=1)
        try:
            await query.message.edit_text(
                text=cap,
                reply_markup=InlineKeyboardMarkup(btn),
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )
        except (MessageNotModified, MessageIdInvalid):
            pass
    else:
        try:
            await query.edit_message_reply_markup(InlineKeyboardMarkup(btn))
        except (MessageNotModified, MessageIdInvalid):
            pass
    await query.answer()


async def _cb_handler_impl(client: Client, query: CallbackQuery):
    MovixData = query.data
    if query.data == "close_data":
        try:
            user = query.message.reply_to_message.from_user.id
        except Exception:
            user = query.from_user.id
        if int(user) != 0 and query.from_user.id != int(user):
            return await query.answer(script.NT_ALRT_TXT, show_alert=True)
        await query.answer("বন্ধ করার জন্য ধন্যবাদ 🙈")
        await query.message.delete()
        try:
            await query.message.reply_to_message.delete()
        except Exception:
            pass

    elif query.data == "pages":
        await query.answer("এটি পেজ বোতাম 😅")

    if query.data.startswith("file"):
        ident, file_id = query.data.split("#")
        user = query.message.reply_to_message.from_user.id if query.message.reply_to_message else query.from_user.id
        try:
            if int(user) not in [query.from_user.id, 0]:
                return await query.answer(script.ALRT_TXT.format(query.from_user.first_name), show_alert=True)
        except Exception:
            pass
        await query.answer(url=f"https://t.me/{temp.U_NAME}?start=file_{query.message.chat.id}_{file_id}")

    elif query.data.startswith("sendfiles"):
        ident, key = query.data.split("#")
        settings = await get_settings(query.message.chat.id)
        try:
            await query.answer(url=f"https://telegram.me/{temp.U_NAME}?start=allfiles_{query.message.chat.id}_{key}")
            return
        except UserIsBlocked:
            await query.answer('বটটি আনব্লক করুন!', show_alert=True)
        except PeerIdInvalid:
            await query.answer(url=f"https://telegram.me/{temp.U_NAME}?start=sendfiles3_{key}")
        except Exception as e:
            logger.error("Error answering sendfiles callback: %s", e)
            await query.answer(url=f"https://telegram.me/{temp.U_NAME}?start=sendfiles4_{key}")



    elif query.data.startswith("autofilter_delete"):
        if query.from_user.id not in ADMINS:
            return await query.answer("আপনার এটি করার যথেষ্ট অধিকার নেই!", show_alert=True)
        await Media.collection.drop()
        if MULTIPLE_DB:    
            await Media2.collection.drop()
        await query.answer("সবকিছু মুছে গেছে")
        await query.message.edit('সব ইনডেক্স করা ফাইল সফলভাবে মুছে ফেলা হয়েছে ✅')

    elif query.data.startswith("checksub"):
        try:
            ident, kk, file_id = query.data.split("#")
            btn = []
            chat = file_id.split("_")[0]
            settings = await get_settings(chat)
            fsub_channels = list(dict.fromkeys((settings.get('fsub', []) if settings else [])+ AUTH_CHANNELS)) 
            if fsub_channels and AUTH_REQ_CHANNELS:
                res1, res2 = await asyncio.gather(
                    is_subscribed(client, query.from_user.id, fsub_channels),
                    is_req_subscribed(client, query.from_user.id, AUTH_REQ_CHANNELS)
                )
                btn += res1 + res2
            elif fsub_channels:
                btn += await is_subscribed(client, query.from_user.id, fsub_channels)
            elif AUTH_REQ_CHANNELS:
                btn += await is_req_subscribed(client, query.from_user.id, AUTH_REQ_CHANNELS)
            if btn:
                btn.append([InlineKeyboardButton("♻️ আবার চেষ্টা করুন ♻️", callback_data=f"checksub#{kk}#{file_id}")])
                try:
                    await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(btn))
                except (MessageNotModified, MessageIdInvalid):
                    pass
                await query.answer(
                    f"👋 হ্যালো {query.from_user.first_name},\n\n"
                    "🛑 আপনি সব প্রয়োজনীয় আপডেট চ্যানেলে জয়েন করেননি।\n"
                    "👉 অনুগ্রহ করে প্রতিটিতে জয়েন করে আবার চেষ্টা করুন।\n",
                    show_alert=True
                )
                return
            await query.answer(url=f"https://t.me/{temp.U_NAME}?start={kk}_{file_id}")
            if query.message.chat.type == enums.ChatType.PRIVATE:
                try:
                    await query.message.delete()
                except MessageDeleteForbidden:
                    pass
        except Exception as e:
            logger.error(f"❌ Error in checksub callback:\n\n{repr(e)}")


    elif query.data.startswith("killfilesdq"):
        if query.from_user.id not in ADMINS:
            return await query.answer("আপনার এটি করার যথেষ্ট অধিকার নেই!", show_alert=True)
        ident, keyword = query.data.split("#", 1)
        await query.message.edit_text(f"<b>ডাটাবেসে আপনার কোয়েরি {keyword}-এর জন্য ফাইল খোঁজা হচ্ছে... অনুগ্রহ করে অপেক্ষা করুন...</b>")
        files, total = await get_bad_files(keyword)
        await query.message.edit_text("<b>ফাইল মোছার প্রক্রিয়া 5 সেকেন্ডে শুরু হবে!</b>")
        await asyncio.sleep(5)
        deleted = 0
        async with lock:
            try:
                for file in files:
                    file_ids = file.file_id
                    file_name = file.file_name
                    result = await Media.collection.delete_one({
                        '_id': file_ids,
                    })
                    if not result.deleted_count and MULTIPLE_DB:
                        result = await Media2.collection.delete_one({
                            '_id': file_ids,
                        })
                    if result.deleted_count:
                        logger.info(
                            f'ꜰɪʟᴇ ꜰᴏᴜɴᴅ ꜰᴏʀ ʏᴏᴜʀ ǫᴜᴇʀʏ {keyword}! ꜱᴜᴄᴄᴇꜱꜱꜰᴜʟʟʏ ᴅᴇʟᴇᴛᴇᴅ {file_name} ꜰʀᴏᴍ ᴅᴀᴛᴀʙᴀꜱᴇ.')
                    deleted += 1
                    if deleted % 20 == 0:
                        await query.message.edit_text(f"<b>ডাটাবেস থেকে ফাইল মোছার প্রক্রিয়া শুরু হয়েছে। সফলভাবে {str(deleted)}টি ফাইল ডাটাবেস থেকে মুছে ফেলা হয়েছে আপনার কোয়েরি {keyword}-এর জন্য!\n\nঅনুগ্রহ করে অপেক্ষা করুন...</b>")
            except Exception as e:
                logger.error("Error In killfiledq: %s", e)
                await query.message.edit_text(f'Error: {e}')
            else:
                await query.message.edit_text(f"<b>ফাইল মোছার প্রক্রিয়া সম্পন্ন হয়েছে!\n\nসফলভাবে {str(deleted)}টি ফাইল ডাটাবেস থেকে মুছে ফেলা হয়েছে আপনার কোয়েরি {keyword}-এর জন্য।</b>")

    elif query.data.startswith("opnsetgrp"):
        ident, grp_id = query.data.split("#")
        userid = query.from_user.id if query.from_user else None
        st = await client.get_chat_member(int(grp_id), userid)
        if (
                st.status != enums.ChatMemberStatus.ADMINISTRATOR
                and st.status != enums.ChatMemberStatus.OWNER
                and str(userid) not in ADMINS
        ):
            await query.answer("আপনার এটি করার অধিকার নেই!", show_alert=True)
            return
        title = query.message.chat.title
        settings = await get_settings(grp_id)
        if settings is not None:
            btn = await group_setting_buttons(int(grp_id))
            reply_markup = InlineKeyboardMarkup(btn)
            await query.message.edit_text(
                text=await get_settings_text(grp_id, title),
                link_preview_options=LinkPreviewOptions(is_disabled=True),
                parse_mode=enums.ParseMode.HTML
            )
            await query.message.edit_reply_markup(reply_markup)

    elif query.data.startswith("opnsetpm"):
        ident, grp_id = query.data.split("#")
        userid = query.from_user.id if query.from_user else None
        st = await client.get_chat_member(int(grp_id), userid)
        if (
                st.status != enums.ChatMemberStatus.ADMINISTRATOR
                and st.status != enums.ChatMemberStatus.OWNER
                and str(userid) not in ADMINS
        ):
            await query.answer("আপনার এটি করার যথেষ্ট অধিকার নেই!", show_alert=True)
            return
        title = query.message.chat.title
        settings = await get_settings(grp_id)
        btn2 = [[
            InlineKeyboardButton(
                "আমার ডিএম চেক করুন 🗳️", url=f"telegram.me/{temp.U_NAME}")
        ]]
        reply_markup = InlineKeyboardMarkup(btn2)
        await query.message.edit_text(f"<b>{title}-এর জন্য আপনার সেটিংস মেনু ডিএমে আপনার কাছে পাঠানো হয়েছে।</b>")
        await query.message.edit_reply_markup(reply_markup)
        if settings is not None:
            btn = await group_setting_buttons(int(grp_id))
            reply_markup = InlineKeyboardMarkup(btn)
            await client.send_message(
                chat_id=userid,
                text=await get_settings_text(grp_id, title),
                reply_markup=reply_markup,
                link_preview_options=LinkPreviewOptions(is_disabled=True),
                parse_mode=enums.ParseMode.HTML
            )

    elif query.data.startswith("show_option"):
        ident, from_user = query.data.split("#")
        btn = [[
            InlineKeyboardButton("⚠️ পাওয়া যাচ্ছে না ⚠️", callback_data=f"unavailable#{from_user}"),
            InlineKeyboardButton("🟢 আপলোড হয়েছে 🟢", callback_data=f"uploaded#{from_user}")
        ], [
            InlineKeyboardButton("♻️ ইতিমধ্যে আছে ♻️", callback_data=f"already_available#{from_user}")
        ], [
            InlineKeyboardButton("📌 এখনো রিলিজ হয়নি 📌", callback_data=f"Not_Released#{from_user}"),
            InlineKeyboardButton("♨️সঠিক বানান লিখুন♨️", callback_data=f"Type_Correct_Spelling#{from_user}")
        ], [
            InlineKeyboardButton("⚜️ হিন্দিতে পাওয়া যাচ্ছে না ⚜️", callback_data=f"Not_Available_In_The_Hindi#{from_user}")
        ]]
        if query.from_user.id in ADMINS:
            reply_markup = InlineKeyboardMarkup(btn)
            try:
                await query.message.edit_reply_markup(reply_markup)
            except Exception:
                pass
            await query.answer("এখানে অপশনগুলো আছে!")
        else:
            await query.answer("আপনার এটি করার যথেষ্ট অধিকার নেই!", show_alert=True)

    elif query.data.split("#")[0] in ["unavailable", "Not_Released", "Type_Correct_Spelling", "Not_Available_In_The_Hindi", "uploaded", "already_available"]:
        key = query.data.split("#")[0]
        ident, from_user = query.data.split("#")
        if query.from_user.id not in ADMINS:
            return await query.answer("আপনার এটি করার যথেষ্ট অধিকার নেই!", show_alert=True)
            
        status_configs = {
            "unavailable": {
                "btn_text": "⚠️ পাওয়া যাচ্ছে না ⚠️", "alert_key": "unalert", "answer": "পাওয়া যাচ্ছে না হিসেবে সেট করা হয়েছে!",
                "pm": "😔 <b>দুঃখিত, মুভিটা পাওয়া যাচ্ছে না</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> ❌ পাওয়া যাচ্ছে না\n🕒 <b>সময় :</b> {time}\n\nঅন্য কোনো মুভি লাগলে আবার রিকোয়েস্ট করুন 👇",
                "sup": "😔 <b>দুঃখিত, মুভিটা পাওয়া যাচ্ছে না</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> ❌ পাওয়া যাচ্ছে না\n🕒 <b>সময় :</b> {time}\n\nঅন্য কোনো মুভি লাগলে আবার রিকোয়েস্ট করুন 👇\n\n<small>ব্লক করেছেন? মেসেজ পেতে বটটি আনব্লক করুন।</small>",
                "search": False
            },
            "Not_Released": {
                "btn_text": "📌 এখনো রিলিজ হয়নি 📌", "alert_key": "nralert", "answer": "এখনো রিলিজ হয়নি হিসেবে সেট করা হয়েছে!",
                "pm": "🕒 <b>মুভিটা এখনো রিলিজ হয়নি</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 📅 এখনো রিলিজ হয়নি\n🕒 <b>সময় :</b> {time}\n\nরিলিজ হলেই আপলোড করা হবে ইনশাআল্লাহ 👇",
                "sup": "🕒 <b>মুভিটা এখনো রিলিজ হয়নি</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 📅 এখনো রিলিজ হয়নি\n🕒 <b>সময় :</b> {time}\n\nরিলিজ হলেই আপলোড করা হবে ইনশাআল্লাহ 👇\n\n<small>ব্লক করেছেন? মেসেজ পেতে বটটি আনব্লক করুন।</small>",
                "search": False
            },
            "Type_Correct_Spelling": {
                "btn_text": "♨️ সঠিক বানান লিখুন ♨️", "alert_key": "wsalert", "answer": "সঠিক বানান হিসেবে সেট করা হয়েছে!",
                "pm": "✍️ <b>দুঃখিত, বানানটা ভুল ছিল!</b>\n\nহ্যালো {mention} 👋\nআপনি যে নামে রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 😑 ভুল বানান\n🕒 <b>সময় :</b> {time}\n\nসঠিক বানানটা গুগলে যাচাই করে আবার সার্চ করুন 👇",
                "sup": "✍️ <b>দুঃখিত, বানানটা ভুল ছিল!</b>\n\nহ্যালো {mention} 👋\nআপনি যে নামে রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 😑 ভুল বানান\n🕒 <b>সময় :</b> {time}\n\nসঠিক বানানটা গুগলে যাচাই করে আবার সার্চ করুন 👇\n\n<small>ব্লক করেছেন? মেসেজ পেতে বটটি আনব্লক করুন।</small>",
                "search": False
            },
            "Not_Available_In_The_Hindi": {
                "btn_text": "⚜️ হিন্দিতে পাওয়া যাচ্ছে না ⚜️", "alert_key": "hnalert", "answer": "হিন্দিতে পাওয়া যাচ্ছে না হিসেবে সেট করা হয়েছে!",
                "pm": "🎧 <b>দুঃখিত, হিন্দি সংস্করণটা পাওয়া যাচ্ছে না</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 🚫 হিন্দিতে উপলব্ধ নয়\n🕒 <b>সময় :</b> {time}\n\nঅন্য ভাষায় থাকলে সার্চ করে দেখুন 👇",
                "sup": "🎧 <b>দুঃখিত, হিন্দি সংস্করণটা পাওয়া যাচ্ছে না</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 🚫 হিন্দিতে উপলব্ধ নয়\n🕒 <b>সময় :</b> {time}\n\nঅন্য ভাষায় থাকলে সার্চ করে দেখুন 👇\n\n<small>ব্লক করেছেন? মেসেজ পেতে বটটি আনব্লক করুন।</small>",
                "search": False
            },
            "uploaded": {
                "btn_text": "🟢 আপলোড হয়েছে 🟢", "alert_key": "upalert", "answer": "আপলোড হয়েছে হিসেবে সেট করা হয়েছে!",
                "pm": "🎬 <b>আপনার মুভি আপলোড হয়েছে!</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> ✅ আপলোড হয়েছে\n🕒 <b>সময় :</b> {time}\n\nএখন গ্রুপে সার্চ করলেই পেয়ে যাবেন 👇",
                "sup": "🎬 <b>আপনার মুভি আপলোড হয়েছে!</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> ✅ আপলোড হয়েছে\n🕒 <b>সময় :</b> {time}\n\nএখন গ্রুপে সার্চ করলেই পেয়ে যাবেন 👇\n\n<small>ব্লক করেছেন? মেসেজ পেতে বটটি আনব্লক করুন।</small>",
                "search": True
            },
            "already_available": {
                "btn_text": "♻️ ইতিমধ্যে আছে ♻️", "alert_key": "alalert", "answer": "ইতিমধ্যে আছে হিসেবে সেট করা হয়েছে!",
                "pm": "🎬 <b>মুভিটা ইতিমধ্যেই ডাটাবেসে আছে!</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 💗 উপলব্ধ আছে\n🕒 <b>সময় :</b> {time}\n\nসার্চ করলেই পেয়ে যাবেন 👇",
                "sup": "🎬 <b>মুভিটা ইতিমধ্যেই ডাটাবেসে আছে!</b>\n\nহ্যালো {mention} 👋\nআপনি যে মুভিটা রিকোয়েস্ট করেছিলেন —\n\n🎞️ <b>মুভি :</b> {content}\n📌 <b>স্ট্যাটাস :</b> 💗 উপলব্ধ আছে\n🕒 <b>সময় :</b> {time}\n\nসার্চ করলেই পেয়ে যাবেন 👇\n\n<small>ব্লক করেছেন? মেসেজ পেতে বটটি আনব্লক করুন।</small>",
                "search": True
            }
        }
        cfg = status_configs[key]
        # --- ডিসিশন বার্তা ব্যবহারকারীর কাছে পৌঁছানোই মূল কাজ ---
        # তথ্যের উৎস: আগে Mongo-র pending রিকোয়েস্ট রেকর্ড (রিস্টার্টেও থাকে),
        # না পেলে রিকোয়েস্ট মেসেজের লেখা থেকে। কোনো ধাপ ব্যর্থ হলেও PM যাবে।
        _req_title = ""
        _title_key = None
        try:
            _doc = await db.get_latest_pending_movie_request(int(from_user))
            if _doc:
                _req_title = str(_doc.get("title") or "")
                _title_key = _doc.get("title_key")
        except Exception:
            logger.exception("Decision: Mongo থেকে রিকোয়েস্ট পড়া যায়নি")
        _msg_text = query.message.text or query.message.caption or ""
        if not _req_title:
            _req_content = extract_request_content(_msg_text)
            _lines = [ln.strip() for ln in str(_req_content).split("\n") if ln.strip()]
            _req_title = _lines[0] if _lines else str(_req_content)
            if "📝" in _req_title and ":" in _req_title:
                _req_title = _req_title.split(":", 1)[1].strip()
            _req_title = re.sub(r"<[^>]+>", "", _req_title).strip()
        if not _title_key and _req_title:
            _title_key = re.sub(r"\s+", " ", _req_title.lower()).strip()
        _req_time = datetime.now(TZ).strftime("%d %b %Y, %I:%M %p")
        try:
            user = await client.get_users(int(from_user))
            _mention = user.mention
        except Exception:
            _mention = f'<a href="tg://user?id={from_user}">বন্ধু</a>'
        btn = [[InlineKeyboardButton(cfg["btn_text"], callback_data=f'{cfg["alert_key"]}#{from_user}')]]
        btn2 = [[
            InlineKeyboardButton('চ্যানেলে জয়েন করুন', url=UPDATE_CHNL_LNK),
            InlineKeyboardButton("স্ট্যাটাস দেখুন", url=f"{query.message.link}")
        ]]
        if cfg["search"]:
            btn2.append([InlineKeyboardButton("🔍 এখানে সার্চ করুন 🔎", url=GRP_LNK)])
        # রিকোয়েস্ট মেসেজে দাগ টানা (HTML escape ছাড়া করলে parse error-এ
        # পুরো হ্যান্ডলার মরে যেত আর ডিসিশন ব্যবহারকারীর কাছে যেত না)
        try:
            import html as _html
            _struck = "<b><strike>" + _html.escape(_msg_text[:3900]) + "</strike></b>"
            await query.message.edit_text(_struck, reply_markup=InlineKeyboardMarkup(btn))
        except Exception:
            try:
                await query.message.edit_reply_markup(InlineKeyboardMarkup(btn))
            except Exception:
                pass
        # Mongo-তে স্ট্যাটাস সেভ — pending থেকে মুক্তি, আবার রিকোয়েস্ট করা যাবে
        if _title_key:
            try:
                await db.set_movie_request_status(int(from_user), _title_key, key)
            except Exception:
                logger.exception("Decision: স্ট্যাটাস সেভ করা যায়নি")
        _pm_text = cfg["pm"].format(mention=_mention, content=_req_title, time=_req_time)
        _delivered = False
        try:
            await client.send_message(
                chat_id=int(from_user), text=_pm_text,
                reply_markup=InlineKeyboardMarkup(btn2))
            _delivered = True
        except Exception as e:
            logger.warning("Decision PM পাঠানো যায়নি (%s): %s", from_user, e)
        if not _delivered and valid_channel_id(SUPPORT_CHAT_ID):
            try:
                await client.send_message(
                    chat_id=int(SUPPORT_CHAT_ID),
                    text=cfg["sup"].format(mention=_mention, content=_req_title, time=_req_time),
                    reply_markup=InlineKeyboardMarkup(btn2))
                _delivered = True
            except Exception:
                logger.exception("Decision: সাপোর্ট গ্রুপেও পাঠানো যায়নি")
        await query.answer(
            cfg["answer"] if _delivered else "স্ট্যাটাস সেট হয়েছে, কিন্তু ব্যবহারকারীকে বার্তা পাঠানো যায়নি (ব্লক করা থাকতে পারে)।",
            show_alert=not _delivered)

    elif query.data.split("#")[0] in ["alalert", "upalert", "unalert", "hnalert", "nralert", "wsalert"]:
        ident, from_user = query.data.split("#")
        alerts = {
            "alalert": "হ্যালো {name}, আপনার রিকোয়েস্ট ইতিমধ্যে আছে ✅",
            "upalert": "হ্যালো {name}, আপনার রিকোয়েস্ট আপলোড হয়েছে 🔼",
            "unalert": "হ্যালো {name}, আপনার রিকোয়েস্ট পাওয়া যাচ্ছে না ⚠️",
            "hnalert": "হ্যালো {name}, এটি হিন্দিতে পাওয়া যাচ্ছে না ❌",
            "nralert": "হ্যালো {name}, মুভি/শোটি এখনো রিলিজ হয়নি 🆕",
            "wsalert": "হ্যালো {name}, ভুল বানানের কারণে আপনার রিকোয়েস্ট বাতিল করা হয়েছে ❗"
        }
        if int(query.from_user.id) == int(from_user):
            user = await client.get_users(from_user)
            msg_text = alerts[ident].format(name=user.first_name)
            await query.answer(msg_text, show_alert=True)
        else:
            await query.answer("আপনার এটি দেখার অনুমতি নেই ❌", show_alert=True)

    elif MovixData.startswith("generate_stream_link"):
        _, file_id = MovixData.split(":")
        if not valid_channel_id(BIN_CHANNEL):
            return await query.answer("⚠️ স্ট্রিম সার্ভার এখনো সেট করা হয়নি (BIN_CHANNEL)। অ্যাডমিনকে জানান।", show_alert=True)
        try:
            user_id = query.from_user.id
            username = query.from_user.mention
            log_msg = await client.send_cached_media(chat_id=BIN_CHANNEL, file_id=file_id,)
            fileName = quote_plus(get_name(log_msg))
            movix_stream = f"{URL}watch/{str(log_msg.id)}/{quote_plus(get_name(log_msg))}?hash={get_hash(log_msg)}"
            movix_download = f"{URL}{str(log_msg.id)}/{quote_plus(get_name(log_msg))}?hash={get_hash(log_msg)}&d=1"
            await query.answer(MSG_ALRT)
            await asyncio.sleep(1)
            await log_msg.reply_text(
                text=f"•• ʟɪɴᴋ ɢᴇɴᴇʀᴀᴛᴇᴅ ꜰᴏʀ ɪᴅ #{user_id} \n•• ᴜꜱᴇʀɴᴀᴍᴇ : {username} \n\n•• ᖴᎥᒪᗴ Nᗩᗰᗴ : {fileName}",
                link_preview_options=LinkPreviewOptions(is_disabled=True),
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🚀 দ্রুত ডাউনলোড 🚀", url=movix_download),  # we download Link
                                                    InlineKeyboardButton('🖥️ অনলাইনে দেখুন 🖥️', url=movix_stream)]])  # web stream Link
            )
            movixuniverse = await query.edit_message_reply_markup(
                reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton("🚀 দ্রুত ডাউনলোড 🚀", url=movix_download),
                        InlineKeyboardButton('🖥️ অনলাইনে দেখুন 🖥️', url=movix_stream)
                    ],
                    [
                        InlineKeyboardButton('📌 আপডেট চ্যানেলে জয়েন করুন 📌', url=UPDATE_CHNL_LNK)
                    ]
                ])
            )
            await asyncio.sleep(DELETE_TIME)
            await movixuniverse.delete()
            return
        except Exception as e:
            logger.error("Callback error: %s", e)
            await query.answer(f"⚠️ স্ট্রিম লিংকে কিছু সমস্যা হয়েছে  \n\n{e}", show_alert=True)
            return


    elif query.data == "prestream":
        await query.answer(text=script.PRE_STREAM_ALERT, show_alert=True)
        movixuniverse = await client.send_photo(
            chat_id=query.message.chat.id,
            photo="https://i.ibb.co/whf8xF7j/photo-2025-07-26-10-42-46-7531339305176793100.jpg",
            caption=script.PRE_STREAM,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🚀 প্রিমিয়াম কিনুন 🚀", callback_data="premium_info")]
            ])
        )
        await asyncio.sleep(DELETE_TIME)
        await movixuniverse.delete()

    elif query.data == "start":
        buttons = start_buttons(temp.U_NAME, UPDATE_CHNL_LNK)
        reply_markup = InlineKeyboardMarkup(buttons)
        current_time = datetime.now(TZ)
        curr_time = current_time.hour
        if curr_time < 12:
            gtxt = "শুভ সকাল 🌞"
        elif curr_time < 17:
            gtxt = "শুভ বিকেল 🌓"
        elif curr_time < 21:
            gtxt = "শুভ সন্ধ্যা 🌘"
        else:
            gtxt = "শুভ রাত্রি 🌑"
        try:
            if len(PICS) == 1:
                PIC = PICS[0]
            else:
                try:
                    PIC = f"{random.choice(PICS_URL)}?r={get_random_mix_id()}"
                except Exception:
                    PIC = random.choice(PICS)
            await client.edit_message_media(
                query.message.chat.id,
                query.message.id,
                InputMediaPhoto(PIC)
            )
        except Exception:
            pass
        await query.message.edit_text(
            text=script.START_TXT.format(query.from_user.mention, gtxt, temp.U_NAME, temp.B_NAME),
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML
        )
        await query.answer(MSG_ALRT)

    elif query.data == "donation":
        buttons = [[
                InlineKeyboardButton('🌲 ডোনেশনের স্ক্রিনশট এখানে পাঠান', url=OWNER_LNK)
            ],[
                InlineKeyboardButton('⇍ পেছনে ⇏', callback_data='about')
            ]]
        reply_markup = InlineKeyboardMarkup(buttons)
        await client.edit_message_media(
            query.message.chat.id,
            query.message.id,
            InputMediaPhoto('https://graph.org/file/99eebf5dbe8a134f548e0.jpg')
        )
        await query.message.edit_text(
            text=script.MOVIXUNIVERSE_DONATION.format(query.from_user.mention, QR_CODE, OWNER_UPI_ID),
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML
        )

    elif query.data == "help":
        buttons = [[
            InlineKeyboardButton('⇋ হোমে ফিরে যান ⇋', callback_data='start')
        ]]
        reply_markup = InlineKeyboardMarkup(buttons)
        await query.message.edit_text(
            text=script.HELP_TXT,
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML
        )

    elif query.data == "about":
        buttons = [[
            InlineKeyboardButton('‼️ Disclaimer ‼️', callback_data='disclaimer'),
            InlineKeyboardButton ('🪔 সোর্স', callback_data='source'),
        ],[
            InlineKeyboardButton('ডোনেশন 💰', callback_data='donation'),
        ],[
            InlineKeyboardButton('⇋ হোমে ফিরে যান ⇋', callback_data='start')
        ]]
        reply_markup = InlineKeyboardMarkup(buttons)
        await query.message.edit_text(
            text=script.ABOUT_TXT.format(temp.U_NAME, temp.B_NAME, OWNER_LNK),
            reply_markup=reply_markup,
            link_preview_options=LinkPreviewOptions(is_disabled=True),
            parse_mode=enums.ParseMode.HTML
        )

    elif query.data == "give_trial":
        try:
            user_id = query.from_user.id
            has_free_trial = await db.check_trial_status(user_id)
            if has_free_trial:
                await query.answer(
                    "🚸 আপনি ইতিমধ্যে একবার আপনার ফ্রি ট্রায়াল নিয়েছেন!\n\n📌 আমাদের প্ল্যানগুলো দেখুন : /plan",
                    show_alert=True
                )
                return
            else:
                await db.give_free_trial(user_id)
                await query.answer("✅ ট্রায়াল চালু হয়েছে!", show_alert=True)

                msg = await client.send_photo(
                    chat_id=query.message.chat.id,
                    photo="https://i.ibb.co/0jC8MSDZ/photo-2025-07-26-10-42-36-7531339283701956616.jpg",
                    caption=(
                        "<b>🥳 অভিনন্দন\n\n"
                        "🎉 আপনি এখন থেকে <u>5 মিনিট</u> ফ্রি ট্রায়াল ব্যবহার করতে পারবেন!\n\n"
                        "প্রিমিয়াম দরকার 👉🏻 /plan</b>"
                    ),
                    parse_mode=enums.ParseMode.HTML,
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("🚀 প্রিমিয়াম কিনুন 🚀", callback_data="premium_info")
                    ]])
                )
                await asyncio.sleep(DELETE_TIME)
                return await msg.delete()
        except Exception:
            logger.exception("Error in give_trial callback")



    elif query.data == "source":
        buttons = [[
            InlineKeyboardButton('ᴅʀᴇᴀᴍxʙᴏᴛᴢ 📜', url='https://github.com/mizanur211053/Movixuniverse-Bot-V2'),
            InlineKeyboardButton('⇋ পেছনে ⇋', callback_data='about')
        ]]
        reply_markup = InlineKeyboardMarkup(buttons)
        await query.message.edit_text(
            text=script.SOURCE_TXT,
            reply_markup=reply_markup,
            parse_mode=enums.ParseMode.HTML
        )

    elif query.data == "ref_point":
        await query.answer(f'আপনার আছে: {await referdb.get_refer_points(query.from_user.id)} রেফারেল পয়েন্ট।', show_alert=True)

    elif query.data == "disclaimer":
            btn = [[
                    InlineKeyboardButton("⇋ পেছনে ⇋", callback_data="about")
                  ]]
            reply_markup = InlineKeyboardMarkup(btn)
            await query.message.edit_text(
                text=(script.DISCLAIMER_TXT),
                reply_markup=reply_markup,
                parse_mode=enums.ParseMode.HTML
            )

    elif query.data == "premium_info":
        try:
            btn = premium_table_buttons() + [[
                InlineKeyboardButton('🤝 বন্ধুদের রেফার করুন', callback_data='reffff'),
                InlineKeyboardButton('🎁 ফ্রি ট্রায়াল', callback_data='give_trial')
            ],[
                InlineKeyboardButton('🏠 হোমে ফিরে যান', callback_data='start')
            ]]
            reply_markup = InlineKeyboardMarkup(btn)
            await client.edit_message_media(
                chat_id=query.message.chat.id,
                message_id=query.message.id,
                media=InputMediaPhoto(media=SUBSCRIPTION, caption=script.BPREMIUM_TXT, parse_mode=enums.ParseMode.HTML),
                reply_markup=reply_markup
            )
        except Exception:
            logger.exception("Exception in 'premium_info' callback")


    elif query.data == "buy_info":
        try:
            btn = premium_page_buttons(OWNER_LNK, OWNER_UPI_ID) + [[
                InlineKeyboardButton('🔙 প্রিমিয়ামে ফিরে যান', callback_data='premium_info')
            ]]
            reply_markup = InlineKeyboardMarkup(btn)
            await client.edit_message_media(
                chat_id=query.message.chat.id,
                message_id=query.message.id,
                media=InputMediaPhoto(media=SUBSCRIPTION, caption=script.PREMIUM_TEXT, parse_mode=enums.ParseMode.HTML),
                reply_markup=reply_markup
            )
        except Exception:
            logger.exception("Exception in 'buy_info' callback")

    elif query.data == "upi_info":
        try:
            btn = [[
                InlineKeyboardButton('• পেমেন্টের  স্ক্রিনশট পাঠান •', url=OWNER_LNK),
            ],[
                InlineKeyboardButton('⇋ পেছনে ⇋', callback_data='buy_info')
            ]]
            reply_markup = InlineKeyboardMarkup(btn)
            await client.edit_message_media(
                chat_id=query.message.chat.id,
                message_id=query.message.id,
                media=InputMediaPhoto(media=SUBSCRIPTION, caption=script.PREMIUM_UPI_TEXT.format(OWNER_UPI_ID), parse_mode=enums.ParseMode.HTML),
                reply_markup=reply_markup
            )
        except Exception:
            logger.exception("Exception in 'upi_info' callback")

    elif query.data == "star_info":
        try:
            btn = [
                InlineKeyboardButton(f"{stars}⭐", callback_data=f"buy_{stars}")
                for stars, days in STAR_PREMIUM_PLANS.items()
            ]
            buttons = [btn[i:i + 2] for i in range(0, len(btn), 2)]
            buttons.append([InlineKeyboardButton("⋞ পেছনে", callback_data="buy_info")])
            reply_markup = InlineKeyboardMarkup(buttons)
            await client.edit_message_media(
                chat_id=query.message.chat.id,
                message_id=query.message.id,
                media=InputMediaPhoto(media=SUBSCRIPTION, caption=script.PREMIUM_STAR_TEXT, parse_mode=enums.ParseMode.HTML),
                reply_markup=reply_markup
            )
        except Exception:
            logger.exception("Exception in 'star' callback")


    elif query.data == "plan_head":
        return await query.answer("পছন্দের প্ল্যানের সারিতে ক্লিক করুন 👇", show_alert=True)

    elif query.data == "search_hint":
        return await query.answer(
            "🎬 মুভির নাম লিখে পাঠান, যেমন: Toofan 2024", show_alert=True)

    elif query.data.startswith("plan_") and query.data[5:].isdigit():
        days = int(query.data[5:])
        if days not in PLANS_BY_DAYS:
            return await query.answer("এই প্ল্যানটি পাওয়া যাচ্ছে না।", show_alert=True)
        try:
            await client.edit_message_media(
                chat_id=query.message.chat.id,
                message_id=query.message.id,
                media=InputMediaPhoto(
                    media=SUBSCRIPTION,
                    caption=plan_detail_text(days),
                    parse_mode=enums.ParseMode.HTML),
                reply_markup=InlineKeyboardMarkup(plan_detail_buttons(days))
            )
        except Exception:
            try:
                await query.message.edit_text(
                    text=plan_detail_text(days),
                    reply_markup=InlineKeyboardMarkup(plan_detail_buttons(days)),
                    parse_mode=enums.ParseMode.HTML)
            except Exception:
                logger.exception("Exception in 'plan detail' callback")

    elif query.data.startswith("grp_pm"):
        _, grp_id = query.data.split("#")
        user_id = query.from_user.id if query.from_user else None
        if not await is_check_admin(client, int(grp_id), user_id):
            return await query.answer(script.NT_ADMIN_ALRT_TXT, show_alert=True)

        btn = await group_setting_buttons(int(grp_id))
        movix = await client.get_chat(int(grp_id))
        await query.message.edit(text=await get_settings_text(grp_id, movix.title), reply_markup=InlineKeyboardMarkup(btn), parse_mode=enums.ParseMode.HTML)


    elif query.data.startswith("setgs"):
        ident, set_type, status, grp_id = query.data.split("#")
        userid = query.from_user.id if query.from_user else None
        if not await is_check_admin(client, int(grp_id), userid):
            await query.answer(script.NT_ADMIN_ALRT_TXT, show_alert=True)
            return
        if status == "True":
            await save_group_settings(int(grp_id), set_type, False)
            await query.answer("বন্ধ ✗")
        else:
            await save_group_settings(int(grp_id), set_type, True)
            await query.answer("চালু ✓")
        settings = await get_settings(int(grp_id))
        if settings is not None:
            btn = await group_setting_buttons(int(grp_id))
            reply_markup = InlineKeyboardMarkup(btn)
            await query.message.edit_reply_markup(reply_markup)
    await query.answer(MSG_ALRT)


@Client.on_callback_query(group=10)
async def cb_handler(client: Client, query: CallbackQuery):
    """সব callback-এর সুরক্ষা মোড়ক: একই পেজে ডবল-ক্লিক (MessageNotModified)
    বা যেকোনো অপ্রত্যাশিত এররে হ্যান্ডলার মরবে না, ব্যবহারকারী উত্তর পাবেন।"""
    try:
        await _cb_handler_impl(client, query)
    except MessageNotModified:
        try:
            await query.answer()
        except Exception:
            pass
    except Exception:
        logger.exception("cb_handler error (data=%s)", getattr(query, "data", None))
        try:
            await query.answer("⚠️ কিছু একটা সমস্যা হয়েছে, আবার চেষ্টা করুন।", show_alert=True)
        except Exception:
            pass


async def auto_filter(client, msg, spoll=False):
    """
    Core auto_filter logic with timing/debug logging removed.
    """
    curr_time = datetime.now(TZ).time()

    async def _schedule_delete(sent_obj, orig_msg, delay):
        try:
            await asyncio.sleep(delay)
            try:
                await sent_obj.delete()
            except Exception:
                pass
            try:
                await orig_msg.delete()
            except Exception:
                pass
        except Exception:
            # ignore scheduling errors
            pass
    m = None
    try:
        if not spoll:
            message = msg
            if message.text.startswith("/"):
                return
            if PREFIX_COMMAND_REGEX.match(message.text):
                return
            if len(message.text) < 100:
                message_text = message.text or ""
                search = message_text.lower()
                m = await message.reply_text(script.SEARCHING_TXT.format(search))
                search = " ".join([x for x in search.split() if x not in REMOVES_WORDS])
                search = SEARCH_CLEAN_REGEX.sub("", search)
                search = search.replace("-", " ")
                search = re.sub(r"[:']", "", search)
                search = re.sub(r"\s+", " ", search).strip()
                files, offset, total_results = await get_search_results(message.chat.id, search, offset=0, filter=True)
                settings = await get_settings(message.chat.id)
                if not files:
                    if settings.get("spell_check"):
                        ai_sts = await m.edit('🤖 অনুগ্রহ করে অপেক্ষা করুন, এআই আপনার বানান যাচাই করছে...')
                        is_misspelled = await ai_spell_check(chat_id=message.chat.id, wrong_name=search)
                        if is_misspelled:
                            await ai_sts.edit(f'✅ এআই পরামর্শ দিয়েছে: <code>{is_misspelled}</code>\n🔍 এটি খোঁজা হচ্ছে...')
                            message.text = is_misspelled
                            await ai_sts.delete()
                            return await auto_filter(client, message)
                        await ai_sts.delete()
                        result = await advantage_spell_chok(client, message)
                        return result
                    else:
                        try:
                            req_btn = InlineKeyboardMarkup([[_movie_req_button(
                                search, message.text,
                                message.from_user.id if message.from_user else 0,
                                message.chat.id,
                                message.chat.title if message.chat else None)]])
                            await m.edit(script.MVE_NT_FND, reply_markup=req_btn)
                            if settings.get('auto_delete'):
                                asyncio.create_task(_schedule_delete(m, message, DELETE_TIME))
                        except Exception:
                            pass
                        return
            else:
                return
        else:
            message = msg.message.reply_to_message
            search, files, offset, total_results = spoll
            m = await message.reply_text(script.SEARCHING_TXT.format(search))
            settings = await get_settings(message.chat.id)
            await msg.message.delete()
        key = f"{message.chat.id}-{message.id}"
        FRESH[key] = search
        temp.GETALL[key] = files
        req = message.from_user.id if message.from_user else 0
        try:
            asyncio.create_task(client.send_reaction(chat_id=message.chat.id, message_id=message.id, emoji="🍿"))
        except Exception:
            pass
        if settings.get('button'):
            btn = [
                [
                    InlineKeyboardButton(text=f"🔗 {get_size(file.file_size)} ≽ " + clean_filename(
                        file.file_name), callback_data=f'file#{file.file_id}'),
                ]
                for file in files
            ]
            btn.insert(0,
                       [
                           InlineKeyboardButton(
                               'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                           InlineKeyboardButton(
                               "ভাষা", callback_data=f"languages#{req}#{key}"),
                           InlineKeyboardButton(
                               "সিজন",  callback_data=f"seasons#{req}#{key}")
                       ]
                       )
            btn.insert(0,
                       [
                           InlineKeyboardButton(
                               "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
                           InlineKeyboardButton(
                               "সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)

                       ])
        else:
            btn = []
            btn.insert(0,
                       [
                           InlineKeyboardButton(
                               'কোয়ালিটি', callback_data=f"qualities#{req}#{key}"),
                           InlineKeyboardButton(
                               "ভাষা", callback_data=f"languages#{req}#{key}"),
                           InlineKeyboardButton(
                               "সিজন",  callback_data=f"seasons#{req}#{key}")
                       ]
                       )
            btn.insert(0,
                       [
                           InlineKeyboardButton(
                               "বিজ্ঞাপন সরান", url=f"https://t.me/{temp.U_NAME}?start=premium", style=enums.ButtonStyle.PRIMARY),
                           InlineKeyboardButton(
                               "সব পাঠান", callback_data=f"sendfiles#{key}", style=enums.ButtonStyle.SUCCESS)
                       ])

        if offset != "":
            req = message.from_user.id if message.from_user else 0
            if ULTRA_FAST_MODE:
                btn.append(
                    [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                        text="1", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")]
                )
            else:
                try:
                    if settings['max_btn']:
                        btn.append(
                            [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                                text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")]
                        )
                    else:
                        btn.append(
                            [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                                text=f"1/{math.ceil(int(total_results)/int(MAX_B_TN))}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")]
                        )
                except KeyError:
                    await save_group_settings(message.chat.id, 'max_btn', True)
                    btn.append(
                        [InlineKeyboardButton("পেজ", callback_data="pages"), InlineKeyboardButton(
                            text=f"1/{math.ceil(int(total_results)/10)}", callback_data="pages"), InlineKeyboardButton(text="পরের ⋟", callback_data=f"next_{req}_{key}_{offset}")]
                    )
        else:
            btn.append([InlineKeyboardButton(
                text="↭ আর কোনো পেজ নেই ↭", callback_data="pages")])

        if settings.get('imdb'):
            imdb = await get_posterx(search, file=(files[0]).file_name) if TMDB_POSTER else await get_poster(search, file=(files[0]).file_name)
        else:
            imdb = None
        cur_time = datetime.now(TZ).time()
        time_difference = timedelta(hours=cur_time.hour, minutes=cur_time.minute, seconds=(cur_time.second+(cur_time.microsecond/1000000))) - \
            timedelta(hours=curr_time.hour, minutes=curr_time.minute,
                      seconds=(curr_time.second+(curr_time.microsecond/1000000)))
        remaining_seconds = "{:.2f}".format(time_difference.total_seconds())
        TEMPLATE = script.IMDB_TEMPLATE_TXT
        if settings.get('template'):
            TEMPLATE = settings['template']
        if imdb:
            cap = TEMPLATE.format(
                query=search,
                title=imdb['title'],
                votes=imdb['votes'],
                aka=imdb["aka"],
                seasons=imdb["seasons"],
                box_office=imdb['box_office'],
                localized_title=imdb['localized_title'],
                kind=imdb['kind'],
                imdb_id=imdb["imdb_id"],
                cast=imdb['cast'],
                runtime=imdb['runtime'],
                countries=imdb['countries'],
                certificates=imdb['certificates'],
                languages=imdb['languages'],
                director=imdb['director'],
                writer=imdb['writer'],
                producer=imdb['producer'],
                composer=imdb['composer'],
                cinematographer=imdb['cinematographer'],
                music_team=imdb['music_team'],
                distributors=imdb['distributors'],
                release_date=imdb['release_date'],
                year=imdb['year'],
                genres=imdb['genres'],
                poster=imdb['poster'],
                plot=imdb['plot'] if settings.get('button') else "N/A",
                rating=imdb['rating'],
                url=imdb['url'],
                **locals()
            )
            temp.IMDB_CAP[message.from_user.id] = cap
            if not settings.get('button'):
                cap += "\n\n<b><u>আপনার অনুরোধ করা ফাইলগুলো এখানে</u></b>\n\n"
                for idx, file in enumerate(files, start=1):
                    cap += f"<b>\n{idx}. <a href='https://telegram.me/{temp.U_NAME}?start=file_{message.chat.id}_{file.file_id}'>[{get_size(file.file_size)}] {clean_filename(file.file_name)}\n</a></b>"
        else:
            temp.IMDB_CAP[message.from_user.id] = None
            if ULTRA_FAST_MODE:
                if settings.get('button'):
                    cap = f"<b>🏷 শিরোনাম : <code>{search}</code>\n⏰ ফলাফল এসেছে : <code>{remaining_seconds} সেকেন্ডে</code>\n\n📝 অনুরোধ করেছেন : {message.from_user.mention}\n⚜️ পরিচালিত : ⚡ {message.chat.title or temp.B_LINK or 'ᴅʀᴇᴀᴍxʙᴏᴛᴢ'} \n\n<u>আপনার অনুরোধ করা ফাইলগুলো এখানে</u> \n\n</b>"
                else:
                    cap = f"<b>🏷 শিরোনাম : <code>{search}</code>\n⏰ ফলাফল এসেছে : <code>{remaining_seconds} সেকেন্ডে</code>\n\n📝 অনুরোধ করেছেন : {message.from_user.mention}\n⚜️ পরিচালিত : ⚡ {message.chat.title or temp.B_LINK or 'ᴅʀᴇᴀᴍxʙᴏᴛᴢ'} \n\n<u>আপনার অনুরোধ করা ফাইলগুলো এখানে</u> \n\n</b>"
                    for idx, file in enumerate(files, start=1):
                        cap += f"<b>\n{idx}. <a href='https://telegram.me/{temp.U_NAME}?start=file_{message.chat.id}_{file.file_id}'>[{get_size(file.file_size)}] {clean_filename(file.file_name)}\n</a></b>"
            else:
                if settings.get('button'):
                    cap = f"<b>🏷 শিরোনাম : <code>{search}</code>\n🧱 মোট ফাইল : <code>{total_results}</code>\n⏰ ফলাফল এসেছে : <code>{remaining_seconds} সেকেন্ডে</code>\n\n📝 অনুরোধ করেছেন : {message.from_user.mention}\n⚜️ পরিচালিত : ⚡ {message.chat.title or temp.B_LINK or 'ᴅʀᴇᴀᴍxʙᴏᴛᴢ'} \n\n<u>আপনার অনুরোধ করা ফাইলগুলো এখানে</u> \n\n</b>"
                else:
                    cap = f"<b>🏷 শিরোনাম : <code>{search}</code>\n🧱 মোট ফাইল : <code>{total_results}</code>\n⏰ ফলাফল এসেছে : <code>{remaining_seconds} সেকেন্ডে</code>\n\n📝 অনুরোধ করেছেন : {message.from_user.mention}\n⚜️ পরিচালিত : ⚡ {message.chat.title or temp.B_LINK or 'ᴅʀᴇᴀᴍxʙᴏᴛᴢ'} \n\n<u>আপনার অনুরোধ করা ফাইলগুলো এখানে</u> \n\n</b>"

                    for idx, file in enumerate(files, start=1):
                        cap += f"<b>\n{idx}. <a href='https://telegram.me/{temp.U_NAME}?start=file_{message.chat.id}_{file.file_id}'>[{get_size(file.file_size)}] {clean_filename(file.file_name)}\n</a></b>"
        sent = None
        try:
            if imdb and imdb.get('poster'):
                try:
                    if TMDB_POSTER:
                        photo = imdb.get('backdrop') if imdb.get('backdrop') and LANDSCAPE_POSTER else imdb.get('poster')
                    else:
                        photo = imdb.get('poster')
                    sent = await message.reply_photo(photo=photo, caption=cap, reply_markup=InlineKeyboardMarkup(btn), parse_mode=enums.ParseMode.HTML)
                    if m:
                        await m.delete()
                except (MediaEmpty, PhotoInvalidDimensions, WebpageMediaEmpty):
                    pic = imdb.get('poster')
                    poster = pic.replace('.jpg', "._V1_UX360.jpg")
                    sent = await message.reply_photo(photo=poster, caption=cap, reply_markup=InlineKeyboardMarkup(btn), parse_mode=enums.ParseMode.HTML)
                    if m:
                        await m.delete()
                except Exception as e:
                    logger.warning("Failed to send poster, falling back to text: %s", e)
                    sent = await message.reply_text(text=cap, reply_markup=InlineKeyboardMarkup(btn), link_preview_options=LinkPreviewOptions(is_disabled=True), parse_mode=enums.ParseMode.HTML)
                    if m:
                        try:
                            await m.delete()
                        except Exception:
                            pass
            else:
                sent = await message.reply_text(text=cap, reply_markup=InlineKeyboardMarkup(btn), link_preview_options=LinkPreviewOptions(is_disabled=True), parse_mode=enums.ParseMode.HTML)
                if m:
                    await m.delete()
        except Exception as e:
            logger.exception("Failed to send result: %s", e)
            return
        try:
            if settings.get('auto_delete'):
                asyncio.create_task(_schedule_delete(sent, message, DELETE_TIME))
        except KeyError:
            try:
                await save_group_settings(message.chat.id, 'auto_delete', True)
            except Exception:
                pass
            asyncio.create_task(_schedule_delete(sent, message, DELETE_TIME))
        return
    except Exception as e:
        logger.exception("Error in auto_filter: %s", e)
        if m is not None:
            try:
                await m.delete()
            except Exception:
                pass
        return

async def ai_spell_check(chat_id, wrong_name):
    def _search_sync(name):
        search_results = imdb.search_movie(name)
        if not search_results or not hasattr(search_results, "titles"):
            return []
        return [movie.title for movie in search_results.titles]
    try:
        # sync IMDb কল event loop আটকাবে না — আলাদা thread-এ, timeout সহ
        movie_list = await asyncio.wait_for(
            asyncio.to_thread(_search_sync, wrong_name), timeout=15)
    except Exception:
        logger.exception("ai_spell_check ব্যর্থ")
        return None
    if not movie_list:
        return
    for _ in range(5):
        closest_match = process.extractOne(wrong_name, movie_list)
        if not closest_match or closest_match[1] <= 80:
            return
        movie = closest_match[0]
        files, _, _ = await get_search_results(chat_id=chat_id, query=movie)
        if files:
            return movie
        movie_list.remove(movie)

async def advantage_spell_chok(client, message):
    # Movix V2: সাজেশন বাটন আর দেখানো হয় না, তাই অকারণ লাইভ poster-fetch বাদ।
    # সরাসরি গুগল বানান-যাচাই + রিকোয়েস্ট বাটন (আগের চূড়ান্ত UI-ই)।
    search = message.text
    user = message.from_user.id if message.from_user else 0
    google = quote_plus(search)
    buttons = [[_movie_req_button(
        search, search, user,
        message.chat.id,
        message.chat.title if message.chat else None)]]
    buttons.append([
        InlineKeyboardButton("🔍 বানান যাচাই",
                             url=f"https://www.google.com/search?q={google}"),
        InlineKeyboardButton("🏠 হোম", callback_data="start"),
    ])
    mention = message.from_user.mention if message.from_user else ""
    d = await message.reply_text(text=script.CUDNT_FND.format(mention), reply_markup=InlineKeyboardMarkup(buttons))
    asyncio.create_task(_delete_after(d, DELETE_TIME))
    return d
