"""Movixuniverse V2 — ব্ল্যাক-গোল্ড প্রিমিয়াম UI হেল্পার।

Telegram HTML-এ <table> নেই, তাই প্রিমিয়াম দামের টেবিলটা inline
keyboard বাটন-গ্রিডে বানানো: প্রতিটি সেল একটা বাটন, দেখতে হুবহু
বর্ডারসহ টেবিল। প্ল্যানের সারিতে ক্লিক করলে ওই প্ল্যানের বিস্তারিত
পেজ আসে (callback: plan_<দিন>)।
"""
from pyrogram import enums
from pyrogram.types import InlineKeyboardButton, CopyTextButton

# (মেয়াদ দিন, দাম টাকা, স্টার) — দাম বদলানো যাবে না, পুরনো বটেরটাই
PREMIUM_PLANS = [
    (7, 10, 10),
    (15, 20, 20),
    (30, 40, 40),
    (45, 55, 55),
    (60, 75, 75),
]

PLANS_BY_DAYS = {days: (taka, stars) for days, taka, stars in PREMIUM_PLANS}


def premium_table_buttons():
    """বর্ডারসহ টেবিলের মতো বাটন-গ্রিড: হেডার সারি + প্রতিটি প্ল্যানের সারি।"""
    rows = [[
        InlineKeyboardButton("মেয়াদ", callback_data="plan_head",
                             style=enums.ButtonStyle.PRIMARY),
        InlineKeyboardButton("দাম", callback_data="plan_head",
                             style=enums.ButtonStyle.PRIMARY),
        InlineKeyboardButton("স্টার", callback_data="plan_head",
                             style=enums.ButtonStyle.PRIMARY),
    ]]
    for days, taka, stars in PREMIUM_PLANS:
        rows.append([
            InlineKeyboardButton(f"{days} দিন", callback_data=f"plan_{days}"),
            InlineKeyboardButton(f"{taka} টাকা", callback_data=f"plan_{days}"),
            InlineKeyboardButton(f"{stars} ⭐", callback_data=f"plan_{days}"),
        ])
    return rows


def premium_page_buttons(owner_lnk, owner_upi_id):
    """প্রিমিয়াম পেজের পুরো কিবোর্ড: টেবিল + স্ক্রিনশট/বন্ধ (+কপি বাটন)।"""
    rows = premium_table_buttons()
    if owner_upi_id:
        rows.append([
            InlineKeyboardButton(
                "বিকাশ/নগদ নাম্বার কপি করুন 📋",
                copy_text=CopyTextButton(text=owner_upi_id),
                style=enums.ButtonStyle.PRIMARY),
        ])
    rows.append([
        InlineKeyboardButton("📸 স্ক্রিনশট পাঠান", url=owner_lnk),
        InlineKeyboardButton("❌ বন্ধ করুন", callback_data="close_data",
                             style=enums.ButtonStyle.DANGER),
    ])
    return rows


def plan_detail_text(days):
    taka, stars = PLANS_BY_DAYS[days]
    return (
        "👑 <b>MOVIXUNIVERSE প্রিমিয়াম</b> 👑\n"
        "━━━━━━━━━━━━━━\n\n"
        f"📅 <b>মেয়াদ :</b> {days} দিন\n"
        f"💳 <b>বিকাশ/নগদে দাম :</b> {taka} টাকা\n"
        f"⭐ <b>টেলিগ্রাম স্টারে দাম :</b> {stars} স্টার\n\n"
        "✅ বিজ্ঞাপন ছাড়া সরাসরি ডাউনলোড\n"
        "✅ কোনো শর্টনার লিংক ওপেন করতে হবে না\n"
        "✅ হাই-স্পিড স্ট্রিমিং ও ডাউনলোড\n\n"
        "👇 পেমেন্টের মাধ্যম বেছে নিন"
    )


def plan_detail_buttons(days):
    _taka, stars = PLANS_BY_DAYS[days]
    return [
        [InlineKeyboardButton("⭐ স্টার দিয়ে কিনুন",
                              callback_data=f"buy_{stars}",
                              style=enums.ButtonStyle.PRIMARY)],
        [InlineKeyboardButton("💳 বিকাশ/নগদে কিনুন",
                              callback_data="upi_info")],
        [InlineKeyboardButton("🔙 পেছনে", callback_data="buy_info")],
    ]


def start_buttons(u_name, update_chnl_lnk):
    """নতুন /start কিবোর্ড (ব্ল্যাক-গোল্ড থিম)।"""
    return [
        [InlineKeyboardButton(
            "👑 প্রিমিয়াম কিনুন 👑",
            url=f"https://t.me/{u_name}?start=premium",
            style=enums.ButtonStyle.PRIMARY)],
        [InlineKeyboardButton("🎬 মুভি খুঁজুন", callback_data="search_hint"),
         InlineKeyboardButton("📢 আপডেট চ্যানেল", url=update_chnl_lnk)],
        [InlineKeyboardButton("🤝 রেফার করুন", callback_data="reffff"),
         InlineKeyboardButton("🎁 ফ্রি ট্রায়াল", callback_data="give_trial")],
        [InlineKeyboardButton("❓ সাহায্য", callback_data="help"),
         InlineKeyboardButton("ℹ️ সম্পর্কে", callback_data="about")],
    ]
