import json
import time
import psycopg2
from confluent_kafka import Consumer, Producer
from confluent_kafka.admin import AdminClient

from signature_service import verify_signature
from nonce_service import check_and_register_nonce
from authorization import (
    authorize_medicine_creation,
    authorize_factory_transaction,
    authorize_stock_order,
    authorize_pharmacy_order,
    authorize_stock_pharmacy_transfer,
)
from prescription_service import authorize_prescription, authorize_dispensing

DEAD_LETTER_TOPIC = "authorization.dead_letter"


# ─────────────────────────────────────────────
# DB CONNECTION
# ─────────────────────────────────────────────
while True:
    try:
        conn = psycopg2.connect(
            host="auth_postgres",
            database="auth_db",
            user="auth_user",
            password="auth_pass"
        )
        cursor = conn.cursor()
        print("Connected to PostgreSQL!", flush=True)
        break
    except psycopg2.OperationalError as e:
        print(f"PostgreSQL not ready: {e}")
        time.sleep(3)


# ─────────────────────────────────────────────
# Kafka readiness
# ─────────────────────────────────────────────
while True:
    try:
        admin = AdminClient({'bootstrap.servers': 'kafka:9092'})
        admin.list_topics(timeout=5)
        print("Kafka ready!")
        break
    except Exception:
        print("Kafka not ready, retrying...")
        time.sleep(3)


# ─────────────────────────────────────────────
# Kafka setup
# ─────────────────────────────────────────────
consumer = Consumer({
    'bootstrap.servers': 'kafka:9092',
    'group.id': 'authorization-group',
    'auto.offset.reset': 'earliest'
})

producer = Producer({'bootstrap.servers': 'kafka:9092'})


# ─────────────────────────────────────────────
# TOPIC ROUTER
# ─────────────────────────────────────────────
TOPIC_ROUTER = {
    'medicine_production': (
        authorize_medicine_creation,
        'medicine_creation.results'
    ),
    'factory_transfers': (
        authorize_factory_transaction,
        'factory_transaction.results'
    ),
    'stock_orders': (
        authorize_stock_order,
        'stock_order.results'
    ),
    'pharmacy_orders': (
        authorize_pharmacy_order,
        'pharmacy_order.results'
    ),
    'stock_transfers': (
        authorize_stock_pharmacy_transfer,
        'stock_pharmacy_txn.results'
    ),
    'patient-prescription-dispensing': (
        authorize_dispensing,
        'dispensing.results'
    ),
    'patient-prescription-generation': (
        authorize_prescription,
        'prescription.results'
    ),
}

consumer.subscribe(list(TOPIC_ROUTER.keys()))
print("Authorization Service Started" , flush = True)


# ─────────────────────────────────────────────
# Helper: safe publish
# ─────────────────────────────────────────────
def publish(topic, message: dict):
    producer.produce(topic, json.dumps(message).encode("utf-8"))
    producer.poll(0)


# ─────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────
while True:
    msg = consumer.poll(1.0)
    if msg is None:
        continue
    if msg.error():
        print("Kafka error:", msg.error())
        continue

    topic = msg.topic()

    if topic not in TOPIC_ROUTER:
        continue

    try:
        data = json.loads(msg.value().decode("utf-8"))
    except Exception:
        print(f"[{topic}] Invalid JSON")
        continue

    print(f"[{topic}] received message")

    authorize_fn, result_topic = TOPIC_ROUTER[topic]


    # ─────────────────────────────────────────
    # 1. Signature verification (PURE LAYER)
    # ─────────────────────────────────────────
    sig_valid, sig_reason = verify_signature(cursor, topic ,data)

    if not sig_valid:
        publish(DEAD_LETTER_TOPIC, {"topic" : topic ,"data": data  })
        print(f"[{topic}] DEAD LETTER (signature)")
        continue


    # ─────────────────────────────────────────
    # 2. Nonce check (replay protection)
    # ─────────────────────────────────────────
    nonce_ok, nonce_reason = check_and_register_nonce(cursor, conn, topic ,data)

    if not nonce_ok:
        publish(result_topic, {"data":data})
        print(f"[{topic}] REJECTED (nonce)")
        continue

    # ─────────────────────────────────────────
    # 3. Business authorization
    # ─────────────────────────────────────────
    allowed, reason = authorize_fn(data, cursor)

    publish(result_topic, {"data": data})

    print(f"[{topic}] {'ALLOWED' if allowed else 'DENIED'}: {reason}")
    producer.poll(0)


