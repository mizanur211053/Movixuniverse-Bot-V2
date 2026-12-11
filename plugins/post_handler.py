import asyncio
import logging
import re
from pyrogram import Client, filters
from pyrogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    Message,
    LinkPreviewOptions
)
from pyrogram.errors import MessageNotModified, MessageTooLong
from plugins.movixfutures.Imdbposter import get_movie_detailsx
from info import ADMINS, MOVIE_UPDATE_CHANNEL, ABOVE_PREVIEW
from utils import temp, valid_channel_id

#code is created by @bharath_boy for public use so atleast don't remove credits
logger = logging.getLogger(__name__)

post_sessions = {}

USE_GETFILE_BUTTON_BY_DEFAULT = True
DEFAULT_WATERMARK = "Join [MovixUniverse](https://t.me/MovixUniverse)"
LANGUAGES_FORMAT = "➥ <b>ভাষা :</b> <code>{langs}</code>"
RESOLUTIONS_FORMAT = "\n➥ <b>কোয়ালিটি :</b> <code>{resolutions}</code>"
OTT_FORMAT = "\n➥ <b>পাওয়া যাবে :</b> <code>{otts}</code>"

TEMPLATES = {
    "classic_emoji": """<b>{title} ({year})</b>
⭐️ <b>রেটিং:</b> {rating}/10
🎭 <b>ধরণ:</b> {genres}
💬 <b>কাহিনি:</b> {plot}""",
    "minimalist": """🎬 <b>{title}</b>
🗓 <b>বছর:</b> {year}
🌟 <b>রেটিং:</b> {rating}""",
    "sparkle_header": """✨ <b>{title}</b> ✨

<b>🗓 বছর:</b> {year} | <b>⭐️ রেটিং:</b> {rating}/10
<b>🎭 ধরণ:</b> {genres}

<i>{plot}</i>""",
    "markdown_style": """🎥 **{title}** ({year})

- **রেটিং**: {rating} / 10 🌟
- **ধরণ**: {genres}

**কাহিনির সারসংক্ষেপ**:
{plot}""",
    "divider_list": """🎬 <b>{title} {year}</b>
━━━━━━━━━━━━━━━━━━
➥ <b>রেটিং :</b> <code>★ {rating}/10</code>
➥ <b>ধরণ :</b> <code>{genres}</code>
""",

    "dashed_box": """- - - - - - - - - - - - - - - - - -
🎥 <b>{title}</b>
- - - - - - - - - - - - - - - - - -

➛ <b>বছর ∥</b> {year}
➛ <b>রেটিং ∥</b> {rating}/10
➛ <b>ধরণ ∥</b> {genres}

<b><u>সারসংক্ষেপ</u></b>
<i>{plot}</i>""",
    "chevron_details": """<b>{title}</b>

» <b>বছর ➣</b> {year}
» <b>রেটিং ➣</b> ★ {rating}/10
» <b>ধরণ ➣</b> {genres}

<b>∥ কাহিনি ∥</b>
└─ <i>{plot}</i>""",
    "bullet_points": """✨ <b><u>{title} ({year})</u></b> ✨

● <b>রেটিং :</b> {rating}/10
● <b>ধরণ :</b> {genres}

<b>💬 কাহিনির সারসংক্ষেপ ➥</b>
<i>{plot}</i>""",
    "clean_grid": """🎬 {title} ({year})

🗓️ <b>বছর ∥</b> {year}
⭐️ <b>রেটিং ∥</b> {rating}/10
🎭 <b>ধরণ ∥</b> {genres}

➣ <i>{plot}</i>"""
}
LANGUAGES = [
    
    "Bengali", "English", "Gujarati", "Hindi", "Kannada", "Malayalam",
    "Marathi", "Punjabi", "Tamil", "Telugu", "Urdu",
    
    "Arabic", "French", "German", "Italian", "Japanese", "Korean",
    "Mandarin", "Portuguese", "Russian", "Spanish"
]
RESOLUTIONS = [
    
    "144p", "240p", "480p", "720p", "1080p", "1440p", "2160p", "4320p",
    
    "BluRay", "BDRip", "WEB-DL", "VOD", "WEBRip", "HDTV",
    "DVDRip", "DVDScr", "TS", "CAM",
    
    "AV1", "HEVC", "x264"
]

OTT_PLATFORMS = [
    
    "Aha",
    "ALTBalaji",
    "JioHotstar",
    "Eros Now",
    "Hoichoi",
    "JioCinema",
    "MX Player",
    "SonyLIV",
    "Sun NXT",
    "Voot",
    "Zee5",

    
    "Amazon Prime Video",  
    "Apple TV+",
    "Crunchyroll",
    "Discovery+",
    "HBO Max",
    "Hulu",
    "Netflix",
    "Paramount+",
    "Peacock",
    "YouTube Premium"
]


@Client.on_message(filters.command("post") & filters.user(ADMINS), group=-4)
async def post_command(client: Client, message: Message):
    if len(message.command) == 1:
        return await message.reply_text("অনুগ্রহ করে একটি মুভির নাম দিন। ব্যবহার: `/post The Dark Knight`")

    movie_name = " ".join(message.command[1:])
    user_id = message.from_user.id
    logger.info(f"User {user_id} initiated post for '{movie_name}'")

    await start_post_session(client, message, user_id, movie_name)

#code is created by @bharath_boy for public use so atleast don't remove credits
async def start_post_session(client: Client, message: Message, user_id: int, movie_name: str):
    movie_details = await get_movie_detailsx(movie_name)
    if not movie_details:
        return await message.reply_text("মুভিটির বিবরণ আনা যায়নি।")

    logger.info(f"User {user_id} is starting post session for '{movie_name}'.")

    if user_id in post_sessions and post_sessions[user_id].get("last_preview_message_id"):
        try:
            await client.delete_messages(message.chat.id, post_sessions[user_id]["last_preview_message_id"])
        except Exception:
            pass

    post_sessions[user_id] = {
        "movie_name": movie_name, "caption": None, "buttons": [],
        "photo_mode": False,
        "use_landscape": True if movie_details.get("backdrop_url") else False,
        "custom_languages": [], "custom_resolutions": [], "custom_otts": [],
        "last_preview_message_id": None, "original_message_id": message.id,
        "custom_poster": None,
        "watermark": DEFAULT_WATERMARK,
        "lang_format": LANGUAGES_FORMAT,
        "ott_format": OTT_FORMAT,
        "res_format": RESOLUTIONS_FORMAT, "active_template": "divider_list",
        "movie_details": movie_details
    }

    if USE_GETFILE_BUTTON_BY_DEFAULT:
        title = movie_details.get("title", "movie")
        year = movie_details.get("year", "")
        movie_year = f"{title} {year}".strip()
        movie_year = re.sub(r"[ *:\.]", "-", movie_year)
        url = f"https://telegram.me/{temp.U_NAME}?start=getfile-{movie_year}"
        post_sessions[user_id]["buttons"].append(
            [InlineKeyboardButton("📥 ফাইল নিন 📥", url=url)])
        logger.info(f"Default 'Get Files' button added for session {user_id}")

    await update_post_preview(client, user_id, message.chat.id, force_resend=True)


async def _build_final_post_content(session: dict, session_id: int):
    movie_details = session["movie_details"]
    if not movie_details:
        return None, None, None

    if not session.get("caption"):
        raw_genres = movie_details.get("genres") or []
        genres_str = raw_genres if isinstance(raw_genres, str) else ", ".join(raw_genres)
        session["caption"] = TEMPLATES[session["active_template"]].format(
            title=movie_details.get("title", "N/A"), year=movie_details.get("year", "N/A"),
            rating=movie_details.get("rating", "N/A"),
            genres=genres_str,
            plot=movie_details.get("plot", "N/A"),
        )

    final_caption = session["caption"]
    if session.get("custom_languages"):
        final_caption += session["lang_format"].format(
            langs=', '.join(session['custom_languages']))
    if session.get("custom_resolutions"):
        final_caption += session["res_format"].format(
            resolutions=', '.join(session['custom_resolutions']))
    if session.get("custom_otts"):
        final_caption += session["ott_format"].format(
            otts=', '.join(session['custom_otts']))
    if session.get("watermark"):
        final_caption += f"\n\n{session['watermark']}"

    keyboard = build_keyboard(session, session_id)
    poster_to_use = session.get("custom_poster") or \
        (movie_details.get("backdrop_url") if session.get(
            "use_landscape") else movie_details.get("poster_url"))

    return final_caption, keyboard, poster_to_use

#code is created by @bharath_boy for public use so atleast don't remove credits
async def update_post_preview(client: Client, session_id: int, chat_id: int, force_resend: bool = False):
    session = post_sessions.get(session_id)
    if not session:
        return

    is_new = not session.get("last_preview_message_id")

    if is_new or force_resend:
        if not is_new:
            try:
                await client.delete_messages(chat_id, session["last_preview_message_id"])
            except Exception:
                pass
        status_msg = await client.send_message(
            chat_id, "<i>বিবরণ আনা হচ্ছে...</i>",
            reply_to_message_id=session["original_message_id"]
        )
        session["last_preview_message_id"] = status_msg.id

    final_caption, keyboard, poster_to_use = await _build_final_post_content(session, session_id)

    if not final_caption:
        return await client.edit_message_text(chat_id, session["last_preview_message_id"], "এই মুভির বিবরণ পাওয়া যায়নি।")

    try:
        if session["photo_mode"] and poster_to_use:
            if force_resend:
                await client.delete_messages(chat_id, session["last_preview_message_id"])
                sent_message = await client.send_photo(chat_id, photo=poster_to_use, caption=final_caption, reply_markup=keyboard, reply_to_message_id=session["original_message_id"])
                session["last_preview_message_id"] = sent_message.id
            else:
                await client.edit_message_caption(chat_id, session["last_preview_message_id"], caption=final_caption, reply_markup=keyboard)
        else:
            text_content = f"<a href='{poster_to_use}'>&#8205;</a>{final_caption}" if poster_to_use else final_caption
            await client.edit_message_text(chat_id, session["last_preview_message_id"], text_content, reply_markup=keyboard, link_preview_options=LinkPreviewOptions(is_disabled=False, show_above_text=ABOVE_PREVIEW))
    except MessageNotModified:
        pass
    except Exception as e:
        logger.error(f"Error updating preview: {e}", exc_info=True)


def build_keyboard(session: dict, session_id: int):
    rows = []
    if session.get("buttons"):
        rows.extend(session["buttons"])

    rows.extend([
        [InlineKeyboardButton("✏️ বোতাম", callback_data=f"post:buttons_menu:{session_id}"),
         InlineKeyboardButton("✏️ ক্যাপশন", callback_data=f"post:edit_caption:{session_id}")],
        [InlineKeyboardButton("🖼️ পোস্টার", callback_data=f"post:set_poster:{session_id}"),
         InlineKeyboardButton(
             "✨ টেমপ্লেট", callback_data=f"post:templates:{session_id}"),
         InlineKeyboardButton("💧 ওয়াটারমার্ক", callback_data=f"post:set_watermark:{session_id}")],
        [InlineKeyboardButton("🗣️ ভাষা", callback_data=f"post:languages:{session_id}"),
         InlineKeyboardButton(
             "📺 কোয়ালিটি", callback_data=f"post:resolutions:{session_id}"),
         InlineKeyboardButton("🌐 OTT", callback_data=f"post:otts:{session_id}")],  
        [InlineKeyboardButton(f"মোড: {'ছবি' if session['photo_mode'] else 'টেক্সট'}", callback_data=f"post:toggle_preview:{session_id}"),
         InlineKeyboardButton(f"পোস্টার: {'ল্যান্ডস্কেপ' if session['use_landscape'] else 'পোর্ট্রেট'}", callback_data=f"post:toggle_poster:{session_id}")],
        [InlineKeyboardButton("✅ পোস্ট করুন", callback_data=f"post:finalize:{session_id}"),
         InlineKeyboardButton("❌ বাতিল করুন", callback_data=f"post:cancel:{session_id}")]
    ])
    return InlineKeyboardMarkup(rows)

#code is created by @bharath_boy for public use so atleast don't remove credits
@Client.on_callback_query(filters.regex(r"^post:"), group=-4)
async def post_callbacks(client: Client, query: CallbackQuery):
    data_parts = query.data.split(":")
    action = data_parts[1]
    session_id = int(data_parts[2])
    extra_data = data_parts[3:]

    if query.from_user.id != session_id:
        return await query.answer("এটি আপনার জন্য নয়!", show_alert=True)

    session = post_sessions.get(session_id)
    if not session:
        await query.answer("সেশন শেষ হয়ে গেছে বা বাতিল করা হয়েছে।", show_alert=True)
        return await query.message.delete()

    force_resend = False

    if action == "back":
        await query.answer()

    elif action in ["languages", "resolutions", "templates", "buttons_menu", "remove_buttons_menu", "otts"]:  
        await query.answer()
        if action == "languages":
            await show_selection_menu(query, session_id, "languages")
        elif action == "resolutions":
            await show_selection_menu(query, session_id, "resolutions")
        elif action == "otts":
            
            await show_selection_menu(query, session_id, "otts")
        elif action == "templates":
            await handle_templates_menu(query, session)
        elif action == "buttons_menu":
            await handle_buttons_menu(query, session_id)
        elif action == "remove_buttons_menu":
            await handle_remove_buttons_menu(query, session)
        return

    elif action in ["select_lang", "select_res", "select_ott"]:  
        await query.answer()
        item = extra_data[0]
        if action == "select_lang":
            if item not in session["custom_languages"]:
                session["custom_languages"].append(item)
            else:
                session["custom_languages"].remove(item)
            await show_selection_menu(query, session_id, "languages")
        elif action == "select_res":
            if item not in session["custom_resolutions"]:
                session["custom_resolutions"].append(item)
            else:
                session["custom_resolutions"].remove(item)
            await show_selection_menu(query, session_id, "resolutions")
        elif action == "select_ott":  
            if item not in session["custom_otts"]:
                session["custom_otts"].append(item)
            else:
                session["custom_otts"].remove(item)
            await show_selection_menu(query, session_id, "otts")
        return

    else:
        
        if action == "edit_buttons":
            await handle_edit_buttons(client, query, session)
        elif action == "add_get_files":
            await handle_add_get_files(session)
            await query.answer("✅ 'ফাইল নিন' বোতাম যোগ করা হয়েছে!")
        elif action == "edit_caption":
            await handle_edit_caption(client, query, session)
        elif action == "set_poster":
            force_resend = await handle_set_poster(client, query, session)
        elif action == "remove_button":
            await handle_remove_button(session, extra_data)
            await handle_remove_buttons_menu(query, session)
            return
        elif action == "select_template":
            await handle_select_template(session, extra_data[0])
        elif action == "toggle_preview":
            force_resend = await handle_toggle_preview(query, session)
        elif action == "toggle_poster":
            force_resend = await handle_toggle_poster(session)
        elif action == "set_watermark":
            await handle_set_watermark(client, query, session)
        elif action == "format_lang":
            await handle_format_lang(client, query, session)
        elif action == "format_res":
            await handle_format_res(client, query, session)
        elif action == "format_ott":
            
            await handle_format_ott(client, query, session)
        elif action == "finalize":
            return await finalize_and_post(client, query, session_id)
        elif action == "cancel":
            return await handle_cancel(client, query, session_id)

    await update_post_preview(client, session_id, query.message.chat.id, force_resend)

#code is created by @bharath_boy for public use so atleast don't remove credits
async def show_selection_menu(query: CallbackQuery, session_id: int, menu_type: str):
    session = post_sessions[session_id]

    
    if menu_type == "languages":
        items, selected, action_prefix, format_action = (
            LANGUAGES, session["custom_languages"], "select_lang", "format_lang")
    elif menu_type == "resolutions":
        items, selected, action_prefix, format_action = (
            RESOLUTIONS, session["custom_resolutions"], "select_res", "format_res")
    elif menu_type == "otts":
        items, selected, action_prefix, format_action = (
            OTT_PLATFORMS, session["custom_otts"], "select_ott", "format_ott")
    else:
        return

    buttons = [InlineKeyboardButton(
        f"✅ {i}" if i in selected else i, callback_data=f"post:{action_prefix}:{session_id}:{i}") for i in items]
    keyboard = [buttons[i:i+3]
                for i in range(0, len(buttons), 3)]  
    keyboard.append([InlineKeyboardButton("⚙️ ফরম্যাট বদলান",
                    callback_data=f"post:{format_action}:{session_id}")])
    keyboard.append([InlineKeyboardButton(
        "✅ সম্পন্ন", callback_data=f"post:back:{session_id}")])
    await query.edit_message_reply_markup(InlineKeyboardMarkup(keyboard))


async def get_user_input(client, query, session, prompt_text):
    ask_msg = await client.send_message(chat_id=query.message.chat.id, text=prompt_text, reply_to_message_id=session.get("original_message_id"))
    try:
        response = await client.listen(chat_id=query.message.chat.id, user_id=query.from_user.id, timeout=300)
        await ask_msg.delete()
        if response:
            await response.delete()
            return response
    except asyncio.TimeoutError:
        await ask_msg.edit("সময় শেষ (5 মিনিট)। কাজটি বাতিল করা হয়েছে।")
        await asyncio.sleep(5)
        await ask_msg.delete()
    return None


async def handle_buttons_menu(query, session_id):
    buttons = [
        [InlineKeyboardButton(
            "➕ লেআউট যোগ/সম্পাদনা করুন", callback_data=f"post:edit_buttons:{session_id}")],
        [InlineKeyboardButton("📥 'ফাইল নিন' বোতাম যোগ করুন",
                              callback_data=f"post:add_get_files:{session_id}")],
        [InlineKeyboardButton(
            "🗑️ একটি বোতাম সরান", callback_data=f"post:remove_buttons_menu:{session_id}")],
        [InlineKeyboardButton("ফিরে যান", callback_data=f"post:back:{session_id}")]
    ]
    await query.edit_message_reply_markup(InlineKeyboardMarkup(buttons))


async def handle_edit_buttons(client: Client, query: CallbackQuery, session: dict):
    response = await get_user_input(client, query, session, "বোতামের লেআউট পাঠান। ফরম্যাট:\n`Button 1 - URL1 | Button 2 - URL2` (একই সারির জন্য)\n`Button 3 - URL3` (নতুন সারির জন্য)")
    if response and response.text:
        new_layout = []
        for row_str in response.text.strip().split('\n'):
            row_btns = [InlineKeyboardButton(text.strip(), url=url.strip()) for btn_str in row_str.split(
                '|') if ' - ' in btn_str for text, url in [btn_str.split(' - ', 1)]]
            if row_btns:
                new_layout.append(row_btns)
        session["buttons"] = new_layout

#code is created by @bharath_boy for public use so atleast don't remove credits
async def handle_add_get_files(session):
    movie_details = session["movie_details"]
    if movie_details:
        title = movie_details.get("title", "movie")
        year = movie_details.get("year", "")
        movie_year = f"{title} {year}".strip()
        url = f"https://telegram.me/{temp.U_NAME}?start=getfile-{movie_year.replace(' ', '-')}"
        session["buttons"].append(
            [InlineKeyboardButton("📥 ফাইল নিন 📥", url=url)])


async def handle_edit_caption(client: Client, query: CallbackQuery, session: dict):
    response = await get_user_input(client, query, session, "নতুন ক্যাপশনের লেখা পাঠান।")
    if response and response.text:
        session["caption"] = response.text


async def handle_set_poster(client: Client, query: CallbackQuery, session: dict):
    response = await get_user_input(client, query, session, "একটি ছবি বা ছবির URL পাঠান। ডিফল্ট পোস্টার ব্যবহার করতে `/reset` পাঠান।")
    if response:
        if response.photo:
            session["custom_poster"] = response.photo.file_id
            if not session["photo_mode"]:
                session["photo_mode"] = True
                await query.answer("আপনি ছবি আপলোড করায় ছবি মোডে বদলে দেওয়া হয়েছে।", show_alert=True)
        elif response.text and response.text.startswith("http"):
            session["custom_poster"] = response.text
        elif response.text and response.text == "/reset":
            session["custom_poster"] = None
    return True


async def handle_set_watermark(client, query, session):
    prompt_text = (
        "ওয়াটারমার্কের লেখা পাঠান। Markdown সমর্থিত।\n\n"
        "• ওয়াটারমার্ক সরাতে `/reset` পাঠান।\n"
        "• ডিফল্ট ওয়াটারমার্ক ব্যবহার করতে `/default` পাঠান।"
    )
    response = await get_user_input(client, query, session, prompt_text)
    if response and response.text:
        if response.text == "/reset":
            session["watermark"] = ""
        elif response.text == "/default":
            session["watermark"] = DEFAULT_WATERMARK
        else:
            session["watermark"] = response.text

#code is created by @bharath_boy for public use so atleast don't remove credits
async def handle_format_lang(client, query, session):
    response = await get_user_input(client, query, session, "ভাষার ফরম্যাট পাঠান। প্লেসহোল্ডার হিসেবে `{langs}` ব্যবহার করুন। ডিফল্টের জন্য `/reset` পাঠান।\n\n বর্তমান: " + session["lang_format"])
    if response and response.text:
        session["lang_format"] = LANGUAGES_FORMAT if response.text == "/reset" else response.text


async def handle_format_res(client, query, session):
    response = await get_user_input(client, query, session, "কোয়ালিটির ফরম্যাট পাঠান। প্লেসহোল্ডার হিসেবে `{resolutions}` ব্যবহার করুন। ডিফল্টের জন্য `/reset` পাঠান।\n\n বর্তমান: " + session["res_format"])
    if response and response.text:
        session["res_format"] = RESOLUTIONS_FORMAT if response.text == "/reset" else response.text




async def handle_format_ott(client, query, session):
    response = await get_user_input(client, query, session, "OTT-এর ফরম্যাট পাঠান। প্লেসহোল্ডার হিসেবে `{otts}` ব্যবহার করুন। ডিফল্টের জন্য `/reset` পাঠান।\n\n বর্তমান: " + session["ott_format"])
    if response and response.text:
        session["ott_format"] = OTT_FORMAT if response.text == "/reset" else response.text


async def handle_templates_menu(query, session):
    buttons = []
    for name in TEMPLATES:
        text = f"✅ {name}" if session.get("active_template") == name else name
        buttons.append([InlineKeyboardButton(
            text, callback_data=f"post:select_template:{query.from_user.id}:{name}")])
    buttons.append([InlineKeyboardButton(
        "ফিরে যান", callback_data=f"post:back:{query.from_user.id}")])
    await query.edit_message_reply_markup(InlineKeyboardMarkup(buttons))


async def handle_select_template(session, template_name):
    session["active_template"] = template_name
    session["caption"] = None

#code is created by @bharath_boy for public use so atleast don't remove credits
async def handle_remove_buttons_menu(query, session):
    buttons = []
    for i, row in enumerate(session["buttons"]):
        for j, btn in enumerate(row):
            buttons.append([InlineKeyboardButton(
                f"❌ {btn.text}", callback_data=f"post:remove_button:{query.from_user.id}:{i}:{j}")])
    if not buttons:
        buttons.append([InlineKeyboardButton(
            "সরানোর মতো কোনো বোতাম নেই", callback_data="noop")])
    buttons.append([InlineKeyboardButton(
        "ফিরে যান", callback_data=f"post:back:{query.from_user.id}")])
    await query.edit_message_reply_markup(InlineKeyboardMarkup(buttons))


async def handle_remove_button(session, extra_data):
    try:
        row_i, col_i = int(extra_data[0]), int(extra_data[1])
        session["buttons"][row_i].pop(col_i)
        if not session["buttons"][row_i]:
            session["buttons"].pop(row_i)
    except (IndexError, ValueError):
        logger.warning("Tried to remove a button that does not exist.")


async def handle_toggle_preview(query: CallbackQuery, session: dict):
    if session.get("custom_poster") and not session["custom_poster"].startswith("http"):
        await query.answer("আপলোড করা ছবি থাকলে টেক্সট মোডে যাওয়া যাবে না।", show_alert=True)
        return False
    session["photo_mode"] = not session["photo_mode"]
    return True


async def handle_toggle_poster(session):
    session["use_landscape"] = not session["use_landscape"]
    return True


async def handle_cancel(client: Client, query: CallbackQuery, session_id: int, _=None):
    if session := post_sessions.pop(session_id, None):
        if session.get("last_preview_message_id"):
            await client.delete_messages(query.message.chat.id, session["last_preview_message_id"])
    target_msg = query.message.reply_to_message or query.message
    await target_msg.reply_text("পোস্ট তৈরি বাতিল করা হয়েছে।")


async def finalize_and_post(client: Client, query: CallbackQuery, session_id: int, _=None):
    session = post_sessions.pop(session_id, None)
    if not session:
        logger.warning(
            f"Finalize called for an expired or invalid session_id: {session_id}")
        return

    await client.delete_messages(query.message.chat.id, session["last_preview_message_id"])
    target_msg = query.message.reply_to_message or query.message
    status_msg = await target_msg.reply_text("<i>চূড়ান্ত করে পোস্ট করা হচ্ছে...</i>")

    final_caption, _, poster_to_use = await _build_final_post_content(session, session_id)
    final_keyboard = InlineKeyboardMarkup(
        session["buttons"]) if session["buttons"] else None

    if not final_caption:
        logger.error(
            f"Failed to fetch movie details for '{session['movie_name']}' during finalization.")
        return await status_msg.edit("পোস্ট করার জন্য মুভির বিবরণ আনা যায়নি। বাতিল করা হচ্ছে।")

    mode = "Photo" if session["photo_mode"] and poster_to_use else "Text"
    if not valid_channel_id(MOVIE_UPDATE_CHANNEL):
        return await status_msg.edit("⚠️ MOVIE_UPDATE_CHANNEL সেট করা নেই — .env-তে আপডেট চ্যানেলের ID বসান।")
    try:
        if mode == "Photo":
            await client.send_photo(
                chat_id=MOVIE_UPDATE_CHANNEL, photo=poster_to_use,
                caption=final_caption, reply_markup=final_keyboard
            )
        else:
            text_content = f"<a href='{poster_to_use}'>&#8205;</a>{final_caption}" if poster_to_use else final_caption
            await client.send_message(
                chat_id=MOVIE_UPDATE_CHANNEL, text=text_content,
                reply_markup=final_keyboard, link_preview_options=LinkPreviewOptions(is_disabled=False, show_above_text=ABOVE_PREVIEW)
            )

        await status_msg.edit("✅ পোস্টটি আপডেট চ্যানেলে পাঠানো হয়েছে।")
        logger.info(
            f"Successfully posted '{session['movie_name']}' to the update channel.")

    except MessageTooLong:
        error_text = "<b>পোস্ট ব্যর্থ হয়েছে</b>\n\nচূড়ান্ত ক্যাপশনটি Telegram বার্তার জন্য বেশি লম্বা (সীমা 4096 অক্ষর)। অনুগ্রহ করে কাহিনি বা অন্য লেখা ছোট করে আবার চেষ্টা করুন।"
        await status_msg.edit(error_text)
        logger.error(
            f"Failed to post '{session['movie_name']}': MessageTooLong error.", exc_info=True)
    except Exception as e:
        error_text = f"আপডেট চ্যানেলে পোস্ট করা যায়নি।\n<b>ত্রুটি:</b> <code>{e}</code>"
        await status_msg.edit(error_text)
        logger.error(
            f"An unexpected error occurred while posting '{session['movie_name']}':", exc_info=True)
