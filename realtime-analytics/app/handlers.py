import logging
from redis.asyncio import Redis

from app.topics import StreamKey
from app.window import add_event

logger = logging.getLogger(__name__)


def _infer_topic_from_data(data: dict) -> str:
    if not isinstance(data, dict):
        return "unknown"

    if "source_factory" in data:
        return "factory_transaction.results"

    if "medicine_name" in data:
        return "medicine_transaction.results"

    return "unknown"


def _extract_entity_for_signature(data: dict) -> str:
    return (
        data.get("source_factory")
        or data.get("medicine_name")
        or data.get("pharmacy")
        or "unknown"
    )


# async def handle_factory_event(redis: Redis, payload: dict) -> None:
#     factory = payload.get("source_factory")
#     medicine = payload.get("target_medicine")
#     pharmacy = payload.get("target_stock")

#     if not factory:
#         logger.warning("factory_event missing source_factory: %s", payload)
#         return

#     await add_event(redis, StreamKey.FACTORIES, factory)

#     if medicine:
#         await add_event(redis, StreamKey.MEDICINES, medicine)

#     if pharmacy:
#         await add_event(redis, StreamKey.PHARMACIES, pharmacy)



# async def handle_medicine_event(redis: Redis, payload: dict) -> None:
#     medicine = payload.get("medicine_name")
#     pharmacy = payload.get("pharmacy")

#     if not medicine:
#         logger.warning("medicine_event missing medicine_name: %s", payload)
#         return

#     await add_event(redis, StreamKey.MEDICINES, medicine)

#     if pharmacy:
#         await add_event(redis, StreamKey.PHARMACIES, pharmacy)

async def handle_factory_event(redis: Redis, payload: dict) -> None:
    # Unwrap the 'data' key if it exists, otherwise use the payload itself
    data = payload.get("data", payload)
    
    factory = data.get("source_factory")
    medicine = data.get("target_medicine")
    pharmacy = data.get("target_stock")

    if not factory:
        logger.warning("factory_event missing source_factory: %s", payload)
        return

    await add_event(redis, StreamKey.FACTORIES, factory)

    if medicine:
        await add_event(redis, StreamKey.MEDICINES, medicine)

    if pharmacy:
        await add_event(redis, StreamKey.PHARMACIES, pharmacy)


async def handle_medicine_event(redis: Redis, payload: dict) -> None:
    # Unwrap the 'data' key if it exists
    data = payload.get("data", payload)
    
    medicine = data.get("medicine_name")
    pharmacy = data.get("pharmacy")

    if not medicine:
        logger.warning("medicine_event missing medicine_name: %s", payload)
        return

    await add_event(redis, StreamKey.MEDICINES, medicine)

    if pharmacy:
        await add_event(redis, StreamKey.PHARMACIES, pharmacy)



async def handle_dead_letter_event(redis: Redis, payload: dict) -> None:
    reason = (payload.get("reason") or "").lower().strip()
    original_data = payload.get("data") or {}

    topic = _infer_topic_from_data(original_data)

    rejection_key = (
        f"{topic}::{reason}" if topic != "unknown" else reason
    )

    await add_event(redis, StreamKey.REJECTIONS, rejection_key)

    if "signature" in reason:
        entity = _extract_entity_for_signature(original_data)
        await add_event(redis, StreamKey.INVALID_SIGNATURE, entity)