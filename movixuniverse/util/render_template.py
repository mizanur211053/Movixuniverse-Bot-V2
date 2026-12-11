
import jinja2
from info import BIN_CHANNEL, URL
from movixuniverse.Bot import movixuniverse
from movixuniverse.util.human_readable import humanbytes
from movixuniverse.util.file_properties import get_file_ids
from movixuniverse.server.exceptions import InvalidHash, FIleNotFound
import urllib.parse
import logging
import aiohttp

logger = logging.getLogger(__name__)

async def render_page(id, secure_hash, src=None):
    if not BIN_CHANNEL or int(BIN_CHANNEL) in (0, -100):
        raise FIleNotFound
    await movixuniverse.get_messages(int(BIN_CHANNEL), int(id))
    file_data = await get_file_ids(movixuniverse, int(BIN_CHANNEL), int(id))
    if not file_data:
        raise FIleNotFound
    if file_data.unique_id[:6] != secure_hash:
        logger.debug(f"link hash: {secure_hash} - {file_data.unique_id[:6]}")
        logger.debug(f"Invalid hash for message with - ID {id}")
        raise InvalidHash

    src = urllib.parse.urljoin(
        URL,
        f"{id}/{urllib.parse.quote_plus(file_data.file_name)}?hash={secure_hash}",
    )

    tag = file_data.mime_type.split("/")[0].strip()
    file_size = humanbytes(file_data.file_size)
    if tag in ["video", "audio"]:
        template_file = "movixuniverse/template/req.html"
    else:
        template_file = "movixuniverse/template/dl.html"

    with open(template_file) as f:
        template = jinja2.Template(f.read(), autoescape=True)

    file_name = file_data.file_name.replace("_", " ")

    return template.render(
        file_name=file_name,
        file_url=src,
        file_size=file_size,
        file_unique_id=file_data.unique_id,
    )
