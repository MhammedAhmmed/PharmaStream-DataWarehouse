import logging
from redis.asyncio import Redis

from app.topics import StreamKey
from app.window import add_event

logger = logging.getLogger(__name__)
def _extract_entity_for_signature(data):
    return (
        data.get("source_factory")
        or data.get("source_stock")
        or data.get("target_medicine")
        or data.get("target_pharmacy")
        or data.get("target_stock")
        or "unknown"
    )

##  factory transactions
async def handle_factory_event(redis: Redis, payload: dict) -> None:
    data = payload.get("data", {})
    factory = data.get("source_factory") ## this must be patload.data.get("source_factory")??
    medicine = data.get("target_medicine")
    pharmacy = data.get("target_stock")

    if not factory:
        logger.warning("factory_event missing source_factory: %s", payload)
        return

    await add_event(redis, StreamKey.FACTORIES, factory)

    if medicine:
        await add_event(redis, StreamKey.MEDICINES, medicine)

    if pharmacy:
        await add_event(redis, StreamKey.PHARMACIES, pharmacy)  ## keep it without changing


## stock transfer must change the topic name (medicine_creation.results ==> stock_pharmacy_txn.results)
async def handle_medicine_event(redis: Redis, payload: dict) -> None:
    data = payload.get("data", {})
    medicine = data.get("target_medicine")
    pharmacy = data.get("target_pharmacy")

    if not medicine:
        logger.warning("medicine_event missing medicine_name: %s", payload)
        return

    await add_event(redis, StreamKey.MEDICINES, medicine)

    if pharmacy:
        await add_event(redis, StreamKey.PHARMACIES, pharmacy) 



async def handle_dead_letter_event(redis: Redis, payload: dict) -> None:
    reason = "invalid signature"
    original_data = payload.get("data") or {}

    topic = payload.get("topic")

    rejection_key = (
        f"{topic}::{reason}" 
    )

    await add_event(redis, StreamKey.REJECTIONS, rejection_key)

    if "signature" in reason:
        entity = _extract_entity_for_signature(original_data)
        await add_event(redis, StreamKey.INVALID_SIGNATURE, entity)