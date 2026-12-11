# Movix V2: sync pymongo-র বদলে async motor — /start-এ event loop আটকায় না
from motor.motor_asyncio import AsyncIOMotorClient
from info import DATABASE_URI, DATABASE_NAME
import logging

logger = logging.getLogger(__name__)

_client = AsyncIOMotorClient(DATABASE_URI)
_db = _client[DATABASE_NAME]


class UserTracker:
    def __init__(self):
        self.user_collection = _db["referusers"]
        self.refer_collection = _db["refers"]

    async def add_user(self, user_id):
        await self.user_collection.update_one(
            {'user_id': user_id}, {'$setOnInsert': {'user_id': user_id}}, upsert=True)

    async def remove_user(self, user_id):
        await self.user_collection.delete_one({'user_id': user_id})

    async def is_user_in_list(self, user_id):
        return bool(await self.user_collection.find_one({'user_id': user_id}))

    async def add_refer_points(self, user_id: int, points: int):
        await self.refer_collection.update_one(
            {'user_id': user_id}, {'$set': {'points': points}}, upsert=True)

    async def get_refer_points(self, user_id: int):
        user = await self.refer_collection.find_one({'user_id': user_id})
        return user.get('points') if user else 0


referdb = UserTracker()
