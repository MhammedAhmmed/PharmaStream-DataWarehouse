# config.py
# ============================================================
# Central configuration for Kafka and Django setup.
# Override via environment variables in production.
# ============================================================

import os
import django

# ── Kafka ─────────────────────────────────────────────────────
KAFKA_CONFIG = {
    'bootstrap.servers': os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092'),
    'group.id': os.getenv('KAFKA_GROUP_ID', 'fraud-detection-service'),
    'auto.offset.reset': 'earliest',
    'enable.auto.commit': False,
}

PRODUCER_CONFIG = {
    'bootstrap.servers': os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092'),
}

# ── Topics ────────────────────────────────────────────────────
TOPICS = {
    'medicine_creation.results': 'medicine_creation.results',
    'stock_order.results': 'stock_order.results',
    'factory_transaction.results': 'factory_transaction.results',
    'pharmacy_order.results': 'pharmacy_order.results',
    'stock_pharmacy_txn.results': 'stock_pharmacy_txn.results',
    'prescription.results': 'prescription.results',
    'dispensing.results': 'dispensing.results'
    # 'dispensing.results': 'dispensing.results',
}

ALL_TOPICS = list(TOPICS.values())

# ── Django ────────────────────────────────────────────────────
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fraud_detection.settings')


def setup_django():
    """Call once before any Django model imports."""
    django.setup()
