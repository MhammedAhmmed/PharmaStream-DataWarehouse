import asyncio
import json
import logging
from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaConnectionError, KafkaError

from app.config import settings
from app.topics import KafkaTopic, ALL_TOPICS
from app.redis_client import get_redis
from app.handlers import (
    handle_factory_event,
    handle_medicine_event,
    handle_dead_letter_event,
)

logger = logging.getLogger(__name__)

# Map topic → handler
TOPIC_HANDLERS = {
    KafkaTopic.FACTORY_RESULTS.value: handle_factory_event, ## need get by value 
    KafkaTopic.MEDICINE_RESULTS.value: handle_medicine_event,
    KafkaTopic.DEAD_LETTER.value:      handle_dead_letter_event,
}

# Retry settings
_MAX_RETRIES   = 10
_RETRY_BACKOFF = 5   # seconds


async def _consume_loop(consumer: AIOKafkaConsumer) -> None:
    redis = await get_redis()
    async for msg in consumer:
        topic   = msg.topic
        handler = TOPIC_HANDLERS.get(topic) 
        # handler = TOPIC_HANDLERS.values(topic)
        if handler is None:
            logger.debug("No handler registered for topic: %s", topic)
            continue

        try:
            payload = json.loads(msg.value)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.error("JSON decode error on topic=%s offset=%s: %s", topic, msg.offset, exc)
            continue

        try:
            await handler(redis, payload)
        except Exception as exc:
            logger.exception("Handler error topic=%s: %s", topic, exc)


async def start_consumer() -> None:
    """Start the Kafka consumer with automatic reconnect on failure."""
    retries = 0
    while retries < _MAX_RETRIES:
        consumer = AIOKafkaConsumer(
            *ALL_TOPICS,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id=settings.KAFKA_GROUP_ID,
            auto_offset_reset=settings.KAFKA_AUTO_OFFSET_RESET,
            value_deserializer=None,   # we do manual JSON parsing
            enable_auto_commit=True,
        )
        try:
            await consumer.start()
            logger.info("Kafka consumer started – subscribed to: %s", ALL_TOPICS)
            retries = 0   # reset on successful connection
            await _consume_loop(consumer)
        except (KafkaConnectionError, KafkaError) as exc:
            retries += 1
            logger.error(
                "Kafka error (attempt %d/%d): %s – retrying in %ds",
                retries, _MAX_RETRIES, exc, _RETRY_BACKOFF,
            )
            await asyncio.sleep(_RETRY_BACKOFF)
        except asyncio.CancelledError:
            logger.info("Kafka consumer task cancelled – shutting down.")
            break
        except Exception as exc:
            logger.exception("Unexpected consumer error: %s", exc)
            retries += 1
            await asyncio.sleep(_RETRY_BACKOFF)
        finally:
            try:
                await consumer.stop()
            except Exception:
                pass

    if retries >= _MAX_RETRIES:
        logger.critical("Kafka consumer gave up after %d retries.", _MAX_RETRIES)
