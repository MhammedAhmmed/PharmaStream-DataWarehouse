#!/usr/bin/env python3
# producer.py
# ============================================================
# Demo producer — sends realistic messages to all 7 Kafka topics.
# Includes both clean messages and fraud scenarios.
#
# Run: python producer.py
#      python producer.py --topic medicine_production   (single topic)
#      python producer.py --fraud-only                 (only fraud msgs)
# ============================================================

import argparse
import json
import logging
import time
from datetime import date, timedelta
from typing import Callable

from confluent_kafka import Producer

from playground.consumer.kafka_config import PRODUCER_CONFIG, TOPICS

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)-8s %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logger = logging.getLogger('producer')


# ── Delivery callback ─────────────────────────────────────────

def _on_delivery(err, msg):
    if err:
        logger.error('Delivery failed for %s: %s', msg.topic(), err)
    else:
        logger.info('Delivered → topic=%-42s partition=%d offset=%d',
                    msg.topic(), msg.partition(), msg.offset())


# ── Helper ────────────────────────────────────────────────────

def today(delta_days: int = 0) -> str:
    return (date.today() + timedelta(days=delta_days)).isoformat()


# ── Message definitions ───────────────────────────────────────
# Each entry: (topic_key, payload_dict, label)

CLEAN_MESSAGES: list[tuple[str, dict, str]] = [

    # ── medicine_production ───────────────────────────────────
    ('medicine_creation.results', {
        'medicine_name':   'Panadol',
        'factory':         'PharmaPlant Alpha',
        'serial_number':   'PND-ALPHA-C001',
        'production_date': today(),
        'expiry_date':     today(365 * 2),
        'quantity':        30,
        'sign':            'sig_c001',
    }, 'Clean: Panadol carton created'),

    ('medicine_creation.results', {
        'medicine_name':   'Augmentin',
        'factory':         'MediFactory Beta',
        'serial_number':   'AUG-BETA-C001',
        'production_date': today(),
        'expiry_date':     today(365 * 2),
        'quantity':        14,
        'sign':            'sig_c002',
    }, 'Clean: Augmentin carton created'),

    ('medicine_creation.results', {
        'medicine_name':   'Panadol',
        'factory':         'PharmaPlant Alpha',
        'serial_number':   'PND-ALPHA-C002',
        'production_date': today(),
        'expiry_date':     today(365 * 2),
        'quantity':        30,
        'sign':            'sig_c003',
    }, 'Clean: Second Panadol carton'),

    # ── stock_orders ──────────────────────────────────────────
    ('stock_order.results', {
        'stock':         'CityStock Cairo',
        'nonce':         'nonce_demo_001',
        'factory':       'PharmaPlant Alpha',
        'medicine_name': 'Panadol',
        'quantity':      2,
        'order_date':    today(),
        'order_id':      'ORD-DEMO-001',
        'sign':          'sig_so001',
    }, 'Clean: CityStock orders 2 Panadol cartons'),

    ('stock_order.results', {
        'stock':         'Delta Stock',
        'nonce':         'nonce_demo_002',
        'factory':       'MediFactory Beta',
        'medicine_name': 'Augmentin',
        'quantity':      1,
        'order_date':    today(),
        'order_id':      'ORD-DEMO-002',
        'sign':          'sig_so002',
    }, 'Clean: Delta Stock orders 1 Augmentin carton'),

    # ── factory_transfers ─────────────────────────────────────
    ('factory_transaction.results', {
        'source_factory':  'PharmaPlant Alpha',
        'target_medicine': 'Panadol',
        'quantity':        2,
        'ssn_list':        ['PND-ALPHA-C001', 'PND-ALPHA-C002'],
        'target_stock':    'CityStock Cairo',
        'order_id':        'ORD-DEMO-001',
        'date':            today(),
        'sign':            'sig_ft001',
    }, 'Clean: Alpha transfers 2 Panadol cartons to CityStock'),

    ('factory_transaction.results', {
        'source_factory':  'MediFactory Beta',
        'target_medicine': 'Augmentin',
        'quantity':        1,
        'ssn_list':        ['AUG-BETA-C001'],
        'target_stock':    'Delta Stock',
        'order_id':        'ORD-DEMO-002',
        'date':            today(),
        'sign':            'sig_ft002',
    }, 'Clean: Beta transfers 1 Augmentin carton to Delta Stock'),

    # ── pharmacy_orders ───────────────────────────────────────
    ('pharmacy_order.results', {
        'pharmacy':      'Seif Pharmacy',
        'nonce':         'nonce_ph_demo_001',
        'stock':         'CityStock Cairo',
        'medicine_name': 'Panadol',
        'quantity':      1,
        'order_date':    today(),
        'order_id':      'ORD-PH-DEMO-001',
        'sign':          'sig_po001',
    }, 'Clean: Seif Pharmacy orders 1 Panadol carton'),

    # ── stock_transfers ───────────────────────────────────────
    ('stock_pharmacy_txn.results', {
        'source_stock':    'CityStock Cairo',
        'target_medicine': 'Panadol',
        'quantity':        1,
        'ssn_list':        ['PND-ALPHA-C001'],
        'target_pharmacy': 'Seif Pharmacy',
        'order_id':        'ORD-PH-DEMO-001',
        'date':            today(),
        'sign':            'sig_st001',
    }, 'Clean: CityStock transfers 1 Panadol to Seif Pharmacy'),

    # ── patient-prescription-generation ──────────────────────
    ('prescription.results', {
        'prescription_id':     'RX-DEMO-001',
        'creation_date':       today(),
        'expiry_date':         today(30),
        'prescription_status': 'NOT-DISPENSED',
        'patient_info':   {'ssn': '29901011234567', 'name': 'Ahmed Hassan'},
        'drug_info':      {'name': 'Panadol', 'frequency': 2},
        'physician_info': {'ssn': '27003201112233', 'name': 'Dr. Khaled Nour'},
        'sign':           'sig_rx001',
    }, 'Clean: Prescription for Ahmed Hassan'),

    # ── patient-prescription-dispensing ──────────────────────
    ('dispensing.results', {
        'pharmacy_id':         1,
        'pharmacy_name':       'Seif Pharmacy',
        'prescription_id':     'RX-DEMO-001',
        'patient_ssn':         '29901011234567',
        'medicine':            'Panadol',
        'signed_date':         today(),
        'frequency':           2,
        'ssn_list':            ['PND-ALPHA-C001'],
        'prescription_status': 'DISPENSED',
        'sign':                'sig_de001',
    }, 'Clean: Seif Pharmacy dispenses RX-DEMO-001 to Ahmed Hassan'),
]


FRAUD_MESSAGES: list[tuple[str, dict, str]] = [

    # MC-001: duplicate serial number
    ('medicine_creation.results', {
        'medicine_name':   'Panadol',
        'factory':         'PharmaPlant Alpha',
        'serial_number':   'PND-ALPHA-C001',        # already created above
        'production_date': today(),
        'expiry_date':     today(365 * 2),
        'quantity':        30,
        'sign':            'sig_fraud_dup',
    }, 'FRAUD MC-001: duplicate serial number PND-ALPHA-C001'),

    # MC-002: unregistered factory
    ('medicine_creation.results', {
        'medicine_name':   'Panadol',
        'factory':         'ShadyLab X',
        'serial_number':   'PND-SHADY-F001',
        'production_date': today(),
        'expiry_date':     today(365 * 2),
        'quantity':        30,
        'sign':            'sig_fraud_factory',
    }, 'FRAUD MC-002: unregistered factory ShadyLab X'),

    # MC-005: expiry before production
    ('medicine_creation.results', {
        'medicine_name':   'Augmentin',
        'factory':         'MediFactory Beta',
        'serial_number':   'AUG-BETA-EXPIRED',
        'production_date': today(),
        'expiry_date':     today(-10),              # 10 days ago
        'quantity':        14,
        'sign':            'sig_fraud_expiry',
    }, 'FRAUD MC-005: expiry date before production date'),

    # SO-001: duplicate order_id
    ('stock_order.results', {
        'stock':         'CityStock Cairo',
        'nonce':         'nonce_demo_999',
        'factory':       'PharmaPlant Alpha',
        'medicine_name': 'Panadol',
        'quantity':      1,
        'order_date':    today(),
        'order_id':      'ORD-DEMO-001',            # already used
        'sign':          'sig_fraud_dupord',
    }, 'FRAUD SO-001: duplicate order_id ORD-DEMO-001'),

    # SO-006: nonce reuse
    ('stock_order.results', {
        'stock':         'Delta Stock',
        'nonce':         'nonce_demo_001',           # already used
        'factory':       'MediFactory Beta',
        'medicine_name': 'Augmentin',
        'quantity':      1,
        'order_date':    today(),
        'order_id':      'ORD-DEMO-NONCE-REUSE',
        'sign':          'sig_fraud_nonce',
    }, 'FRAUD SO-006: nonce reuse nonce_demo_001'),

    # SO-007: quantity exceeds max_per_stock
    ('stock_order.results', {
        'stock':         'CityStock Cairo',
        'nonce':         'nonce_demo_maxstock',
        'factory':       'PharmaPlant Alpha',
        'medicine_name': 'Panadol',
        'quantity':      9999,                      # max is 1980
        'order_date':    today(),
        'order_id':      'ORD-DEMO-OVERSTOCK',
        'sign':          'sig_fraud_maxstock',
    }, 'FRAUD SO-007: quantity 9999 exceeds max_per_stock=1980'),

    # FT-001: factory never produced this medicine
    ('factory_transaction.results', {
        'source_factory':  'PharmaPlant Alpha',     # never produced Augmentin
        'target_medicine': 'Augmentin',
        'quantity':        1,
        'ssn_list':        ['AUG-BETA-C001'],
        'target_stock':    'CityStock Cairo',
        'order_id':        'ORD-DEMO-NOPROD',
        'date':            today(),
        'sign':            'sig_fraud_noprod',
    }, 'FRAUD FT-001: factory shipping medicine it never produced'),

    # PO-002: quantity exceeds max_per_pharmacy
    ('pharmacy_order.results', {
        'pharmacy':      'El-Ezaby Cairo',
        'nonce':         'nonce_ph_demo_maxph',
        'stock':         'CityStock Cairo',
        'medicine_name': 'Panadol',
        'quantity':      999,                       # max is 42
        'order_date':    today(),
        'order_id':      'ORD-PH-DEMO-OVER',
        'sign':          'sig_fraud_maxph',
    }, 'FRAUD PO-002: quantity 999 exceeds max_per_pharmacy=42'),

    # ST-001: stock shipping more than it received
    ('stock_pharmacy_txn.results', {
        'source_stock':    'Delta Stock',
        'target_medicine': 'Panadol',
        'quantity':        500,                     # Delta Stock has 0 Panadol
        'ssn_list':        ['PND-ALPHA-C002'],
        'target_pharmacy': 'El-Ezaby Cairo',
        'order_id':        'ORD-PH-DEMO-OVERSHIP',
        'date':            today(),
        'sign':            'sig_fraud_overship',
    }, 'FRAUD ST-001: Delta Stock shipping Panadol it never received'),

    # RX-003: frequency exceeds max_per_patient
    ('prescription.results', {
        'prescription_id':     'RX-DEMO-FRAUD-001',
        'creation_date':       today(),
        'expiry_date':         today(30),
        'prescription_status': 'NOT-DISPENSED',
        'patient_info':   {'ssn': '30005159876543', 'name': 'Sara Mohamed'},
        'drug_info':      {'name': 'Augmentin', 'frequency': 99},  # max is 2
        'physician_info': {'ssn': '27003201112233', 'name': 'Dr. Khaled Nour'},
        'sign':           'sig_fraud_freq',
    }, 'FRAUD RX-003: frequency 99 exceeds max_per_patient=2'),

    # RX-004: expiry before creation
    ('prescription.results', {
        'prescription_id':     'RX-DEMO-FRAUD-002',
        'creation_date':       today(),
        'expiry_date':         today(-5),           # 5 days ago
        'prescription_status': 'NOT-DISPENSED',
        'patient_info':   {'ssn': '29901011234567', 'name': 'Ahmed Hassan'},
        'drug_info':      {'name': 'Panadol', 'frequency': 1},
        'physician_info': {'ssn': '26512301234123', 'name': 'Dr. Mona Samir'},
        'sign':           'sig_fraud_rxdate',
    }, 'FRAUD RX-004: prescription expiry before creation date'),

    # DE-002: dispensing to wrong patient
    ('dispensing.results', {
        'pharmacy_id':         1,
        'pharmacy_name':       'Seif Pharmacy',
        'prescription_id':     'RX-DEMO-001',       # written for Ahmed Hassan
        'patient_ssn':         '30005159876543',    # Sara Mohamed — wrong patient
        'medicine':            'Panadol',
        'signed_date':         today(),
        'frequency':           2,
        'ssn_list':            ['PND-ALPHA-C001'],
        'prescription_status': 'DISPENSED',
        'sign':                'sig_fraud_wrongpatient',
    }, 'FRAUD DE-002: dispensing to wrong patient'),
]


# ── Producer ──────────────────────────────────────────────────

def produce_messages(messages: list[tuple[str, dict, str]], delay: float = 0.5):
    producer = Producer(PRODUCER_CONFIG)
    sent = 0

    for topic_key, payload, label in messages:
        topic = TOPICS.get(topic_key, topic_key)
        logger.info('→ [%s] %s', topic, label)

        producer.produce(
            topic    = topic,
            value    = json.dumps(payload).encode('utf-8'),
            callback = _on_delivery,
        )
        producer.poll(0)
        sent += 1
        time.sleep(delay)

    producer.flush()
    logger.info('Done — sent %d messages.', sent)


# ── CLI ───────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Medical fraud detection demo producer')
    parser.add_argument('--topic', help='Send messages for one topic only (use topic_key)')
    parser.add_argument('--fraud-only', action='store_true', help='Send only fraud messages')
    parser.add_argument('--clean-only', action='store_true', help='Send only clean messages')
    parser.add_argument('--delay', type=float, default=0.3,
                        help='Delay in seconds between messages (default: 0.3)')
    args = parser.parse_args()

    if args.fraud_only:
        messages = FRAUD_MESSAGES
    elif args.clean_only:
        messages = CLEAN_MESSAGES
    else:
        # Clean first so fraud messages reference records that exist
        messages = CLEAN_MESSAGES + FRAUD_MESSAGES

    if args.topic:
        messages = [(t, p, l) for t, p, l in messages if t == args.topic]
        if not messages:
            logger.error('No messages found for topic_key: %s', args.topic)
            return

    logger.info('Producing %d messages (delay=%.1fs)…', len(messages), args.delay)
    produce_messages(messages, delay=args.delay)


if __name__ == '__main__':
    main()