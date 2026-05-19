import time
import uuid
import logging
from redis.asyncio import Redis
from app.config import settings

logger = logging.getLogger(__name__)

SEPARATOR = "::"   # member format: "entity::uuid" so Zset need each one use unique id 


async def add_event(redis: Redis, key: str, entity: str) -> None:
    """Push a single event into the sliding-window ZSET."""
    score  = time.time()
    member = f"{entity}{SEPARATOR}{uuid.uuid4().hex}"
    try:
        await redis.zadd(key, {member: score})
    except Exception as exc:
        logger.error("ZSET add failed key=%s entity=%s: %s", key, entity, exc)


async def get_window(redis: Redis, key: str) -> list[str]:
    now   = time.time()
    start = now - settings.WINDOW_SIZE_SECONDS
    try:
        members: list[str] = await redis.zrangebyscore(key, start, now)
    except Exception as exc:
        logger.error("ZSET range failed key=%s: %s", key, exc)
        return []
    return [m.split(SEPARATOR)[0] for m in members]


async def trim_window(redis: Redis, key: str) -> None:
    """Remove events older than the current window (keeps the ZSET lean)."""
    cutoff = time.time() - settings.WINDOW_SIZE_SECONDS
    try:
        await redis.zremrangebyscore(key, "-inf", cutoff)
    except Exception as exc:
        logger.error("ZSET trim failed key=%s: %s", key, exc)
