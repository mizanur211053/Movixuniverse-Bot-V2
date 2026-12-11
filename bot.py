import plugins.listener  # noqa: F401
import logging
import logging.config
from pyrogram import idle, __version__
from pyrogram.raw.all import layer
import time
from pyrogram.errors import FloodWait
import asyncio
from datetime import date, datetime
from pathlib import Path
from aiohttp import web
from database.ia_filterdb import Media, Media2, ensure_search_indexes
from database.users_chats_db import db
from info import MULTIPLE_DB, ON_HEROKU, LOG_STR, LOG_CHANNEL, PORT, TIMEZONE, TZ, BIND_ADDRESS
from utils import temp
from Script import script
from plugins import web_server, check_expired_premium, keep_alive
from movixuniverse.Bot import movixuniverse
from movixuniverse.util.keepalive import ping_server
from movixuniverse.Bot.clients import initialize_clients
from PIL import Image

Image.MAX_IMAGE_PIXELS = 500_000_000

logger = logging.getLogger(__name__)

import re as _re
class _SecretMaskFilter(logging.Filter):
    """লগে টোকেন/API key জাতীয় মান মাস্ক করে।"""
    _patterns = [
        _re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b"),          # bot token
        _re.compile(r"(mongodb(?:\+srv)?://[^:/@\s]+:)[^@\s]+(@)"),  # mongo password
        _re.compile(r"((?:api[_-]?key|token|secret|password)\s*[=:]\s*)\S+", _re.I),
    ]
    def filter(self, record):
        try:
            msg = record.getMessage()
            masked = msg
            masked = self._patterns[0].sub("<BOT_TOKEN>", masked)
            masked = self._patterns[1].sub(r"\1<***>\2", masked)
            masked = self._patterns[2].sub(r"\1<***>", masked)
            if masked != msg:
                record.msg = masked
                record.args = ()
        except Exception:
            pass
        return True

logging.getLogger().addFilter(_SecretMaskFilter())
logging.config.fileConfig('logging.conf')
logging.getLogger().setLevel(logging.INFO)
logging.getLogger("pyrogram").setLevel(logging.ERROR)
logging.getLogger("imdbpy").setLevel(logging.ERROR)
logging.getLogger("aiohttp").setLevel(logging.ERROR)
logging.getLogger("aiohttp.web").setLevel(logging.ERROR)
logging.getLogger("pymongo").setLevel(logging.WARNING)

try:
    import uvloop
    uvloop.install()
    logger.info("uvloop installed as event-loop policy.")
except ImportError:
    pass

botStartTime = time.time()

def get_plugins_names(plugins_dir="plugins"):
    plugins_path = Path(plugins_dir)
    if not plugins_path.exists():
        logger.warning("Plugins directory not found: %s", plugins_path)
        return []

    return [
        ".".join(file.relative_to(plugins_path).with_suffix("").parts)
        for file in sorted(plugins_path.rglob("*.py"))
        if file.name != "__init__.py"
    ]

async def movixuniverse_start():
    logger.info('\n\nInitializing Movixuniverse')
    movixuniverse.loop = asyncio.get_running_loop()
    await movixuniverse.start()
    bot_info = await movixuniverse.get_me()
    movixuniverse.username = bot_info.username
    await initialize_clients()
    plugins_names = get_plugins_names()
    if plugins_names:
        logger.info("Plugins Loaded: %d plugins found.", len(plugins_names))
    else:
        logger.warning("No plugins found.")

    if ON_HEROKU:
        asyncio.create_task(ping_server())
    b_users, b_chats = await db.get_banned()
    temp.BANNED_USERS = set(b_users)
    temp.BANNED_CHATS = set(b_chats)
    await Media.ensure_indexes()
    await ensure_search_indexes()
    if MULTIPLE_DB:
        await Media2.ensure_indexes()
        logger.info("Multiple Database Mode On. Now Files Will Be Save In Second DB If First DB Is Full")
    else:
        logger.info("Single DB Mode On ! Files Will Be Save In First Database")
    
    me = bot_info
    temp.ME = me.id
    temp.U_NAME = me.username
    temp.B_NAME = me.first_name
    temp.B_LINK = me.mention
    movixuniverse.username = '@' + me.username
    asyncio.create_task(check_expired_premium(movixuniverse))
    
    logger.info(f"{me.first_name} with Pyrogram v{__version__} (Layer {layer}) started on {me.username}.")
    logger.info(LOG_STR)
    logger.info(script.LOGO)
    today = date.today()
    now = datetime.now(TZ)
    current_time = now.strftime("%I:%M:%S %p")
    if LOG_CHANNEL and LOG_CHANNEL != -100:
        try:
            await movixuniverse.send_message(chat_id=LOG_CHANNEL, text=script.RESTART_TXT.format(temp.B_LINK, today, current_time, TIMEZONE))
        except Exception as e:
            logger.warning(f"LOG_CHANNEL-এ রিস্টার্ট বার্তা পাঠানো যায়নি: {e}")
    app = web.AppRunner(await web_server())
    await app.setup()
    bind_address = BIND_ADDRESS
    await web.TCPSite(app, bind_address, PORT).start()
    asyncio.create_task(keep_alive())

    try:
        await idle()
    finally:
        logger.info("বট বন্ধ হচ্ছে — graceful shutdown...")
        await app.cleanup()
        await movixuniverse.stop()

if __name__ == '__main__':
    try:
        logger.info('Service started...')
        asyncio.run(movixuniverse_start())
    except FloodWait as e:
        # পুরো স্টার্টআপ আবার না চালিয়ে পরিষ্কারভাবে থামো — systemd/Docker restart করবে
        logger.error(f"FloodWait! {e.value} সেকেন্ড অপেক্ষা করে আবার চালু করুন।")
        raise SystemExit(1)
    except KeyboardInterrupt:
        logger.info('Service stopped. Bye.')