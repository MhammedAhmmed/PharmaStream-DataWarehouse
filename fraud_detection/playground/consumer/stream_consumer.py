import json
import logging
import signal
import sys
import time

from confluent_kafka import Consumer, KafkaError, KafkaException
from kafka_config import KAFKA_CONFIG, ALL_TOPICS, setup_django

setup_django()

from playground.handlers.MedicineProductionHandler import MedicineProductionHandler
from playground.handlers.StockOrdersHandler import StockOrdersHandler
from playground.handlers.FactoryTransfersHandler import FactoryTransfersHandler
from playground.handlers.PharmacyOrdersHandler import PharmacyOrdersHandler
from playground.handlers.StockTransfersHandler import StockTransfersHandler
from playground.handlers.PrescriptionGenerationHandler import PrescriptionGenerationHandler
from playground.handlers.PrescriptionDispensingHandler import PrescriptionDispensingHandler

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)-8s %(name)s — %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logger = logging.getLogger('consumer')

Handler_Map = {
    'medicine_creation.results': MedicineProductionHandler(),
    'stock_order.results': StockOrdersHandler(),
    'factory_transaction.results': FactoryTransfersHandler(),
    'pharmacy_order.results': PharmacyOrdersHandler(),
    'stock_pharmacy_txn.results': StockTransfersHandler(),
    'prescription.results': PrescriptionGenerationHandler(),
    'dispensing.results': PrescriptionDispensingHandler(),
    # 'dispensing.results': PrescriptionDispensingHandler(),
}

_running = True


def _handle_signal(sig, frame):
    global _running
    logger.info('Shutdown signal received — draining and exiting…')
    _running = False


signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


def run():
    print("starting consuming ")
    consumer = Consumer(KAFKA_CONFIG)

    target_topics = set(ALL_TOPICS)
    current_subscription = set()

    last_metadata_check = 0.0
    check_interval = 60.0  # Retry checking for missing topics every 60 seconds

    try:
        while _running:
            now = time.monotonic()

            # ── Topic Discovery & Subscription Logic ──
            # If we haven't found all topics yet, and it's been more than 60s since our last check
            if current_subscription != target_topics and (now - last_metadata_check) >= check_interval:
                try:
                    # Fetch cluster metadata (timeout 5s so we don't block forever)
                    cluster_meta = consumer.list_topics(timeout=5.0)
                    existing_topics = set(cluster_meta.topics.keys())

                    # Find which of our target topics actually exist right now
                    available_targets = target_topics.intersection(existing_topics)

                    # Update subscription if the available topics have changed
                    if available_targets != current_subscription:
                        if available_targets:
                            consumer.subscribe(list(available_targets))
                            logger.info('Subscribed to available topics: %s', available_targets)
                        else:
                            logger.info('No target topics exist in the cluster yet.')
                        current_subscription = available_targets

                    missing_topics = target_topics - current_subscription
                    if missing_topics:
                        logger.warning('Topics still missing (will retry in %ds): %s', check_interval, missing_topics)

                except Exception as e:
                    logger.error('Failed to fetch topic metadata: %s', e)

                last_metadata_check = time.monotonic()

            # ── Consume Logic ──
            # If no topics are available yet, sleep briefly to avoid pegging the CPU, then loop again
            if not current_subscription:
                time.sleep(1.0)
                continue

            msg = consumer.poll(timeout=1.0)

            if msg is None:
                continue

            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    logger.debug('Reached end of partition %s [%d]',
                                 msg.topic(), msg.partition())
                else:
                    raise KafkaException(msg.error())
                continue

            topic = msg.topic()

            # ── Deserialise ──
            try:
                payload = json.loads(msg.value().decode('utf-8'))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                logger.error('Failed to deserialise message on %s: %s', topic, exc)
                consumer.commit(message=msg)  # skip malformed message
                continue

            handler = Handler_Map.get(topic)
            if not handler:
                logger.warning('No handler registered for topic: %s', topic)
                consumer.commit(message=msg)
                continue

            print(topic, payload)

            result = handler.process(payload, topic)
            if result.success:
                consumer.commit(message=msg)
                if result.has_flags:
                    logger.warning(
                        'FRAUD FLAGS on %s stream_id=%s score=%.3f flags=%s',
                        topic,
                        result.stream_id,
                        sum(0.1 for _ in result.flags),  # placeholder; real score in DB
                        [f['rule_id'] for f in result.flags],
                    )
            else:
                if 'Validation failed' in (result.error or ''):
                    logger.error('Validation error on %s — skipping: %s', topic, result.error)
                    consumer.commit(message=msg)
                else:
                    logger.error('Handler error on %s — will retry: %s', topic, result.error)
    finally:
        logger.info('Closing consumer...')
        consumer.close()


if __name__ == '__main__':
    run()
    sys.exit(0)