import json
import logging
import signal
import sys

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
}

_running = True

def _handle_signal(sig, frame):
    global _running
    logger.info('Shutdown signal received — draining and exiting…')
    _running = False

signal.signal(signal.SIGINT,  _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


def run():
    print("starting consuming ")
    consumer = Consumer(KAFKA_CONFIG)
    consumer.subscribe(ALL_TOPICS)

    try:
        while _running:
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

            handler = Handler_Map[topic]
            if not handler:
                logger.warning('No handler registered for topic: %s', topic)
                consumer.commit(message=msg)
                continue

            print(topic, payload)

            result = handler.process(payload, topic)
            if result.success:
                print("yesssssssssssssssss")
                consumer.commit(message=msg)
                if result.has_flags:
                    logger.warning(
                        'FRAUD FLAGS on %s stream_id=%s score=%.3f flags=%s',
                        topic,
                        result.stream_id,
                        sum(0.1 for _ in result.flags),   # placeholder; real score in DB
                        [f['rule_id'] for f in result.flags],
                    )
            else:
                print("nooooooooooooooooooo")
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
