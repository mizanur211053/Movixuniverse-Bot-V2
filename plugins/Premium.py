from pyrogram import enums

import logging
import datetime
from Script import script 
from info import ADMINS, PREMIUM_LOGS, STAR_PREMIUM_PLANS, SUBSCRIPTION, TZ
from utils import get_seconds, temp
from database.users_chats_db import db 
import asyncio
from pyrogram import Client, filters 
from pyrogram.errors.exceptions.bad_request_400 import MessageTooLong
from pyrogram.types import (
    LinkPreviewOptions,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    PreCheckoutQuery
)

logger = logging.getLogger(__name__)


@Client.on_message(filters.command("remove_premium") & filters.user(ADMINS))
async def remove_premium(client, message):
    if len(message.command) == 2:
        user_id = int(message.command[1])
        user = await client.get_users(user_id)
        if await db.remove_premium_access(user_id):
            await message.reply_text("ব্যবহারকারীকে সফলভাবে সরানো হয়েছে !")
            await client.send_message(
                chat_id=user_id,
                text=script.PREMIUM_END_TEXT.format(user.mention)
            )
        else:
            await message.reply_text("ব্যবহারকারীকে সরানো যায়নি !\nআপনি কি নিশ্চিত, এটি একটি প্রিমিয়াম ব্যবহারকারীর আইডি ছিল ?")
    else:
        await message.reply_text("ব্যবহার : /remove_premium user_id") 


@Client.on_message(filters.command("myplan"))
async def myplan(client, message):
    try:
        user = message.from_user.mention
        user_id = message.from_user.id
        data = await db.get_user(user_id)

        if data and data.get("expiry_time"):
            expiry = data.get("expiry_time")
            expiry_ist = expiry.astimezone(TZ)
            expiry_str_in_ist = expiry_ist.strftime("%d-%m-%Y\n⏱️ মেয়াদ শেষের সময় : %I:%M:%S %p")

            current_time = datetime.datetime.now(TZ)
            time_left = expiry_ist - current_time
            days = time_left.days
            if days < 0:
                time_left_str = "মেয়াদ শেষ"
            else:
                hours, remainder = divmod(time_left.seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                time_left_str = f"{days} দিন, {hours} ঘণ্টা, {minutes} মিনিট"

            caption = (
                f"⚜️ <b>প্রিমিয়াম ব্যবহারকারীর তথ্য :</b>\n\n"
                f"👤 <b>ব্যবহারকারী :</b> {user}\n"
                f"⚡ <b>ব্যবহারকারীর আইডি :</b> <code>{user_id}</code>\n"
                f"⏰ <b>বাকি সময় :</b> {time_left_str}\n"
                f"⌛️ <b>মেয়াদ শেষের তারিখ :</b> {expiry_str_in_ist}"
            )

            await message.reply_photo(
                photo=SUBSCRIPTION, 
                caption=caption,
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("🔥 প্ল্যান বাড়ান", callback_data="premium_info")]]
                )
            )
        else:
            await message.reply_photo(
                photo="https://i.ibb.co/gMrpRQWP/photo-2025-07-09-05-21-32-7524948058832896004.jpg", 
                caption=(
                    f"<b>হ্যালো {user},\n\n"
                    f"আপনার কোনো সক্রিয় প্রিমিয়াম প্ল্যান নেই।\n"
                    f"প্রিমিয়াম সুবিধা উপভোগ করতে আমাদের সাবস্ক্রিপশন কিনুন।</b>"
                ),
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("💎 প্রিমিয়াম প্ল্যান দেখুন", callback_data='premium_info')]]
                )
            )
    except Exception as e:
        logger.error("myplan error: %s", e)

@Client.on_message(filters.command("get_premium") & filters.user(ADMINS))
async def get_premium(client, message):
    if len(message.command) == 2:
        user_id = int(message.command[1])
        user = await client.get_users(user_id)
        data = await db.get_user(user_id)  
        if data and data.get("expiry_time"):
            expiry = data.get("expiry_time") 
            expiry_ist = expiry.astimezone(TZ)
            expiry_str_in_ist = expiry_ist.strftime("%d-%m-%Y\n⏱️ মেয়াদ শেষের সময় : %I:%M:%S %p")            
            current_time = datetime.datetime.now(TZ)
            time_left = expiry_ist - current_time
            days = time_left.days
            if days < 0:
                time_left_str = "মেয়াদ শেষ"
            else:
                hours, remainder = divmod(time_left.seconds, 3600)
                minutes, seconds = divmod(remainder, 60)
                time_left_str = f"{days} দিন, {hours} ঘণ্টা, {minutes} মিনিট"
            await message.reply_text(f"⚜️ প্রিমিয়াম ব্যবহারকারীর তথ্য :\n\n👤 ব্যবহারকারী : {user.mention}\n⚡ ব্যবহারকারীর আইডি : <code>{user_id}</code>\n⏰ বাকি সময় : {time_left_str}\n⌛️ মেয়াদ শেষের তারিখ : {expiry_str_in_ist}")
        else:
            await message.reply_text("এই ব্যবহারকারীর কোনো প্রিমিয়াম তথ্য ডাটাবেসে পাওয়া যায়নি !")
    else:
        await message.reply_text("ব্যবহার : /get_premium user_id")

@Client.on_message(filters.command("add_premium") & filters.user(ADMINS))
async def give_premium_cmd_handler(client, message):
    if len(message.command) == 4:
        time_zone = datetime.datetime.now(TZ)
        current_time = time_zone.strftime("%d-%m-%Y\n⏱️ যোগদানের সময় : %I:%M:%S %p") 
        user_id = int(message.command[1])  
        user = await client.get_users(user_id)
        time = message.command[2]+" "+message.command[3]
        seconds = await get_seconds(time)
        if seconds > 0:
            await db.extend_premium(user_id, seconds)
            data = await db.get_user(user_id)
            expiry = data.get("expiry_time")   
            expiry_str_in_ist = expiry.astimezone(TZ).strftime("%d-%m-%Y\n⏱️ মেয়াদ শেষের সময় : %I:%M:%S %p")         
            await message.reply_text(f"প্রিমিয়াম সফলভাবে যোগ করা হয়েছে ✅\n\n👤 ব্যবহারকারী : {user.mention}\n⚡ ব্যবহারকারীর আইডি : <code>{user_id}</code>\n⏰ প্রিমিয়াম অ্যাক্সেস : <code>{time}</code>\n\n⏳ যোগদানের তারিখ : {current_time}\n\n⌛️ মেয়াদ শেষের তারিখ : {expiry_str_in_ist}", link_preview_options=LinkPreviewOptions(is_disabled=True))
            await client.send_message(
                chat_id=user_id,
                text=f"👋 হ্যালো {user.mention},\nপ্রিমিয়াম কেনার জন্য ধন্যবাদ।\nউপভোগ করুন !! ✨🎉\n\n⏰ প্রিমিয়াম অ্যাক্সেস : <code>{time}</code>\n⏳ যোগদানের তারিখ : {current_time}\n\n⌛️ মেয়াদ শেষের তারিখ : {expiry_str_in_ist}", link_preview_options=LinkPreviewOptions(is_disabled=True)              
            )    
            await client.send_message(PREMIUM_LOGS, text=f"#Added_Premium\n\n👤 ব্যবহারকারী : {user.mention}\n⚡ ব্যবহারকারীর আইডি : <code>{user_id}</code>\n⏰ প্রিমিয়াম অ্যাক্সেস : <code>{time}</code>\n\n⏳ যোগদানের তারিখ : {current_time}\n\n⌛️ মেয়াদ শেষের তারিখ : {expiry_str_in_ist}", link_preview_options=LinkPreviewOptions(is_disabled=True))
                    
        else:
            await message.reply_text(
                "❌ ভুল সময়ের ফরম্যাট ❗\n"
                "🕒 অনুগ্রহ করে ব্যবহার করুন: <code>1 day</code>, <code>1 hour</code>, <code>1 min</code>, <code>1 month</code>, বা <code>1 year</code>"
            )
    else:
        await message.reply_text(
            "📌 ব্যবহার: <code>/add_premium user_id time</code>\n"
            "📅 উদাহরণ: <code>/add_premium 123456 1 month</code>\n"
            "🧭 গৃহীত ফরম্যাট: <code>1 day</code>, <code>1 hour</code>, <code>1 min</code>, <code>1 month</code>, <code>1 year</code>"
            )

@Client.on_message(filters.command("premium_users") & filters.user(ADMINS))
async def premium_user(client, message):
    aa = await message.reply_text("<i>আনা হচ্ছে...</i>")
    new = " প্রিমিয়াম ব্যবহারকারীদের তালিকা :\n\n"
    user_count = 1
    users = await db.get_all_premium_user_data()
    async for data in users:
        expiry = data.get("expiry_time")
        if not expiry:
            continue
        expiry_ist = expiry.astimezone(TZ)
        expiry_str_in_ist = expiry_ist.strftime("%d-%m-%Y\n⏱️ মেয়াদ শেষের সময় : %I:%M:%S %p")            
        current_time = datetime.datetime.now(TZ)
        time_left = expiry_ist - current_time
        days = time_left.days
        if days < 0:
            time_left_str = "মেয়াদ শেষ"
        else:
            hours, remainder = divmod(time_left.seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            time_left_str = f"{days} দিন, {hours} ঘণ্টা, {minutes} মিনিট"
        
        try:
            user_obj = await client.get_users(data['id'])
            mention = user_obj.mention
        except Exception:
            mention = f"<a href='tg://user?id={data['id']}'>ব্যবহারকারী</a>"
            
        new += f"{user_count}. {mention}\n👤 ব্যবহারকারীর আইডি : {data['id']}\n⏳ মেয়াদ শেষের তারিখ : {expiry_str_in_ist}\n⏰ বাকি সময় : {time_left_str}\n"
        user_count += 1
    try:    
        await aa.edit_text(new)
    except MessageTooLong:
        with open('usersplan.txt', 'w+') as outfile:
            outfile.write(new)
        await message.reply_document('usersplan.txt', caption="পেইড ব্যবহারকারী:")


@Client.on_message(filters.command("plan"))
async def plan(client, message):
    user_id = message.from_user.id
    users = message.from_user.mention
    log_message = (
        f"<b><u>🚫 এই ব্যবহারকারী /plan দেখার চেষ্টা করেছেন</u> {temp.B_LINK}\n\n"
        f"- আইডি - `{user_id}`\n- নাম - {users}</b>")
    btn = [[
            InlineKeyboardButton('• প্রিমিয়াম কিনুন •', callback_data='buy_info'),
        ],[
            InlineKeyboardButton('• বন্ধুদের রেফার করুন', callback_data='reffff'),
            InlineKeyboardButton('ফ্রি ট্রায়াল •', callback_data='free')
        ],[
            InlineKeyboardButton('🚫 বন্ধ করুন 🚫', callback_data='close_data', style=enums.ButtonStyle.DANGER)
        ]]
    msg = await message.reply_photo(
        photo="https://graph.org/file/86da2027469565b5873d6.jpg",
        caption=script.BPREMIUM_TXT,
        reply_markup=InlineKeyboardMarkup(btn)
    )
    await client.send_message(PREMIUM_LOGS, log_message)
    await asyncio.sleep(300)
    await msg.delete()
    await message.delete()


# Telegram Star Payment Method 👇
# Credit - @BeingXAnonymous

@Client.on_callback_query(filters.regex(r"buy_\d+"))
async def premium_button(client, callback_query: CallbackQuery):
    try:
        amount = int(callback_query.data.split("_")[1])
        payload = getattr(message.successful_payment, "invoice_payload", "") or ""
        if amount in STAR_PREMIUM_PLANS and payload == f"dreamxpremium_{amount}":
            try:
                buttons = [[
                    InlineKeyboardButton("স্টার দিয়ে পেমেন্ট করুন ??", pay=True, style=enums.ButtonStyle.PRIMARY)
                ], [
                    InlineKeyboardButton("? বন্ধ করুন ?", callback_data="close_data", style=enums.ButtonStyle.DANGER)
                ]]
                reply_markup = InlineKeyboardMarkup(buttons)
                await client.send_invoice(
                    chat_id=callback_query.message.chat.id,
                    title="প্রিমিয়াম সাবস্ক্রিপশন",
                    description=f"{amount} স্টার পেমেন্ট করুন এবং {STAR_PREMIUM_PLANS[amount]} এর জন্য প্রিমিয়াম পান",
                    payload=f"dreamxpremium_{amount}",
                    currency="XTR",
                    prices=[
                        LabeledPrice(
                            label="প্রিমিয়াম সাবস্ক্রিপশন", 
                            amount=amount
                        ) 
                    ],
                    reply_markup=reply_markup
                )
                await callback_query.answer()
            except Exception as e:
                logger.error("Error sending invoice: %s", e)
                await callback_query.answer("🚫 আপনার পেমেন্ট প্রক্রিয়া করতে ত্রুটি হয়েছে। আবার চেষ্টা করুন।", show_alert=True)
        else:
            await callback_query.answer("⚠️ ভুল প্রিমিয়াম প্যাকেজ।", show_alert=True)
    except Exception as e:
        logger.error("Error In buy_: %s", e)
 
@Client.on_pre_checkout_query()
async def pre_checkout_handler(client, query: PreCheckoutQuery):
    try:
        if query.payload.startswith("dreamxpremium_"):
            await query.answer(ok=True)
        else:
            await query.answer(ok=False, error_message="⚠️ ভুল ক্রয়ের ধরন।")
    except Exception as e:
        logger.error("Pre-checkout error: %s", e)
        await query.answer(ok=False, error_message="🚫 অপ্রত্যাশিত ত্রুটি ঘটেছে।")

@Client.on_message(filters.successful_payment)
async def successful_premium_payment(client, message):
    try:
        amount = int(message.successful_payment.total_amount)
        user_id = message.from_user.id
        time_zone = datetime.datetime.now(TZ)
        current_time = time_zone.strftime("%d-%m-%Y | %I:%M:%S %p") 
        if amount in STAR_PREMIUM_PLANS:
            time = STAR_PREMIUM_PLANS[amount]
            seconds = await get_seconds(time)
            if seconds > 0:
                await db.extend_premium(user_id, seconds)
                data = await db.get_user(user_id)
                expiry = data.get("expiry_time")
                expiry_str_in_ist = expiry.astimezone(TZ).strftime("%d-%m-%Y | %I:%M:%S %p")    
                await message.reply(text=f"স্টার ব্যবহার করে প্রিমিয়াম সার্ভিস কেনার জন্য ধন্যবাদ ✅\n\nসাবস্ক্রিপশনের সময় - {time}\nমেয়াদ শেষ হবে - {expiry_str_in_ist}", link_preview_options=LinkPreviewOptions(is_disabled=True))                
                await client.send_message(PREMIUM_LOGS, text=f"#Purchase_Premium_With_Star\n\n👤 ব্যবহারকারী - {message.from_user.mention}\n\n⚡ ব্যবহারকারীর আইডি - <code>{user_id}</code>\n\n🚫 স্টার পেমেন্ট - {amount}⭐\n\n⏰ প্রিমিয়াম অ্যাক্সেস - {time}\n\n⌛️ যোগদানের তারিখ - {current_time}\n\n⌛️ মেয়াদ শেষের তারিখ - {expiry_str_in_ist}", link_preview_options=LinkPreviewOptions(is_disabled=True))
            else:
                await message.reply("⚠️ ভুল প্রিমিয়াম সময়।")
        else:
            await message.reply("⚠️ ভুল প্রিমিয়াম প্যাকেজ।")
    except Exception as e:
        logger.error("Error Processing Premium Payment: %s", e)
        await message.reply("✅ আপনার পেমেন্টের জন্য ধন্যবাদ! (বিস্তারিত লগ করতে ত্রুটি হয়েছে)")
