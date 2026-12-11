import os
import aiohttp
from pyrogram import Client, filters
from pyrogram.types import Message
from info import ADMINS

IMGBB_API_KEY = os.environ.get('IMGBB_API_KEY', '')

@Client.on_message(filters.command(["img", "cup", "telegraph"], prefixes="/") & filters.reply & filters.user(ADMINS))
async def c_upload(client, message: Message):
    if not IMGBB_API_KEY:
        return await message.reply_text("IMGBB_API_KEY সেট করা নেই (.env দেখুন)।")
    reply = message.reply_to_message
    if not reply.media:
        return await message.reply_text("ক্লাউডে আপলোড করতে একটি মিডিয়ায় রিপ্লাই দিন।")
    if reply.document and reply.document.file_size > 5 * 1024 * 1024:  # 5 MB
        return await message.reply_text("ফাইলের আকারের সীমা 5 MB।")
    msg = await message.reply_text("প্রক্রিয়াকরণ চলছে...")
    try:
        downloaded_media = await reply.download()
        if not downloaded_media:
            return await msg.edit_text("ডাউনলোডের সময় কিছু ভুল হয়েছে।")
        with open(downloaded_media, "rb") as f:
            img_bytes = f.read()
        os.remove(downloaded_media)

        data = aiohttp.FormData()
        data.add_field('key', IMGBB_API_KEY)
        data.add_field('image', img_bytes, filename="image.jpg")
        
        async with aiohttp.ClientSession() as session:
            async with session.post("https://api.imgbb.com/1/upload", data=data) as resp:
                status_code = resp.status
                if status_code == 200:
                    result = await resp.json()
        
        if status_code == 200:
            if result.get("success"):
                await msg.edit_text(f"{result['data']['url']}")
            else:
                await msg.edit_text("কিছু ভুল হয়েছে। অনুগ্রহ করে পরে আবার চেষ্টা করুন।")
        else:
            await msg.edit_text("কিছু ভুল হয়েছে। অনুগ্রহ করে পরে আবার চেষ্টা করুন।")

    except Exception as e:
        await msg.edit_text(f"ত্রুটি: {str(e)}")
