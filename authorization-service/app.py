import json, time
import psycopg2
from confluent_kafka import Consumer, Producer
from confluent_kafka.admin import AdminClient

from signature_service import verify_signature, get_signer_id
from nonce_service import check_and_register_nonce
from audit_service import log_event

from authorization import (
    authorize_medicine_creation,
    authorize_factory_transaction,
    authorize_stock_order,
    authorize_pharmacy_order,           # add
    authorize_stock_pharmacy_transfer,  # add
)
from prescription_service import authorize_prescription, authorize_dispensing

# ── DB connection ────────────────────────────────────────────────────────────
# ── DB connection ────────────────────────────────────────────────────────────
while True:
    try:
        conn = psycopg2.connect(
            host="auth_postgres",
            database="auth_db",
            user="auth_user",
            password="auth_pass"
        )
        print("Connected to PostgreSQL!", flush=True)
        break
    except psycopg2.OperationalError as e:
        print(f"PostgreSQL not ready ({e}), retrying in 3s...")
        time.sleep(3)

cursor = conn.cursor()

print("Waiting for Kafka...")

while True:
    try:
        admin = AdminClient({'bootstrap.servers': 'kafka:9092'})
        meta = admin.list_topics(timeout=5)
        print("Kafka ready!")
        break
    except Exception:
        print("Kafka not ready, retrying in 3 seconds...")
        time.sleep(3)
# ── Kafka ─────────────────────────────────────────────────────────────────────
consumer = Consumer({
    'bootstrap.servers': 'kafka:9092',
    'group.id': 'authorization-group',
    'auto.offset.reset': 'earliest'
})

producer = Producer({'bootstrap.servers': 'kafka:9092'})

ALL_TOPICS = [
    'medicine_creation.requests',
    'factory_transaction.requests',
    'stock_order.requests',
    'pharmacy_order.requests',
    'stock_pharmacy_txn.requests',
    'dispensing.requests',
    'prescription.requests',
]

TOPIC_ROUTER = {
    'medicine_creation.requests':   (authorize_medicine_creation,       'medicine_creation.results',   'medicine_creation'),
    'factory_transaction.requests': (authorize_factory_transaction,      'factory_transaction.results', 'factory_txn'),
    'stock_order.requests':         (authorize_stock_order,              'stock_order.results',         'stock_order'),
    'pharmacy_order.requests':      (authorize_pharmacy_order,           'pharmacy_order.results',      'pharmacy_order'),
    'stock_pharmacy_txn.requests':  (authorize_stock_pharmacy_transfer,  'stock_pharmacy_txn.results',  'stock_pharmacy_txn'),
    'dispensing.requests':          (authorize_dispensing,               'dispensing.results',          'dispensing'),
    'prescription.requests':        (authorize_prescription,             'prescription.results',        'prescription'),
}
consumer.subscribe(ALL_TOPICS)
print("Authorization Service Started — listening on all 7 streams.")

# ── Main loop ─────────────────────────────────────────────────────────────────
while True:
    msg = consumer.poll(1.0)
    if msg is None:
        continue
    if msg.error():
        print("Kafka error:", msg.error())
        continue

    topic = msg.topic()
    value = msg.value()
    if value is None:
        continue

    try:
        data = json.loads(value.decode("utf-8"))
    except Exception:
        print("Invalid JSON")
        continue

    print(f"[{topic}] received message")

    if topic not in TOPIC_ROUTER:
        continue

    authorize_fn, result_topic, stream_type = TOPIC_ROUTER[topic]
    sender_id = get_signer_id(topic, data)

    # ── Step 1: Signature verification ──────────────────────────────────────
    sig_valid, sig_reason = verify_signature(cursor, topic, data)
    if not sig_valid:
        result = {"authorized": False, "reason": f"signature: {sig_reason}", "data": data}
        producer.produce(result_topic, json.dumps(result).encode())
        producer.flush()
        log_event(cursor, conn, topic, stream_type, sender_id, data,
                  authorized=False, deny_reason=sig_reason, signature_valid=False)
        print(f"[{topic}] REJECTED (signature): {sig_reason}")
        continue

    # ── Step 2: Nonce / replay protection ────────────────────────────────────
    nonce_ok, nonce_reason = check_and_register_nonce(cursor, conn, topic, data)
    if not nonce_ok:
        result = {"authorized": False, "reason": f"replay: {nonce_reason}", "data": data}
        producer.produce(result_topic, json.dumps(result).encode())
        producer.flush()
        log_event(cursor, conn, topic, stream_type, sender_id, data,
                  authorized=False, deny_reason=nonce_reason, signature_valid=True)
        print(f"[{topic}] REJECTED (nonce): {nonce_reason}")
        continue

    # ── Step 3: Business authorization ───────────────────────────────────────
    allowed, reason = authorize_fn(data, cursor)

    result = {"authorized": allowed, "reason": reason, "data": data}
    producer.produce(result_topic, json.dumps(result).encode())
    producer.flush()

    log_event(cursor, conn, topic, stream_type, sender_id, data,
              authorized=allowed, deny_reason=reason if not allowed else None,
              signature_valid=True)

    print(f"[{topic}] {'ALLOWED' if allowed else 'DENIED'}: {reason}")

# import json
# import psycopg2
# from confluent_kafka import Consumer, Producer
# from confluent_kafka.admin import AdminClient, NewTopic

# from authorization import (
#     authorize_medicine_creation,
#     authorize_factory_transaction,
#     authorize_stock_order
# )

# # =========================
# # PostgreSQL Connection
# # =========================

# import time

# while True:
#     try:
#         conn = psycopg2.connect(
#             host="postgres",
#             database="auth_db",
#             user="auth_user",
#             password="auth_pass"
#         )
#         print("Connected to PostgreSQL!")
#         break
#     except psycopg2.OperationalError:
#         print("PostgreSQL not ready, retrying in 3 seconds...")
#         time.sleep(3)
        
# cursor = conn.cursor()


# # -----------------------------
# # Kafka Admin Client
# # -----------------------------

# # admin_client = AdminClient({
# #     "bootstrap.servers": "kafka:9092"
# # })

# # # -----------------------------
# # # Topics to create
# # # -----------------------------
# # topics = [
# #     "medicine_creation.requests",
# #     "factory_transaction.requests",
# #     "stock_order.requests",
# #     "medicine_creation.results",
# #     "factory_transaction.results",
# #     "stock_order.results"
# # ]

# # # -----------------------------
# # # Create topics
# # # -----------------------------
# # new_topics = [NewTopic(topic, num_partitions=1, replication_factor=1) for topic in topics]

# # fs = admin_client.create_topics(new_topics)

# # for topic, f in fs.items():
# #     try:
# #         f.result()  # Block until topic creation is complete
# #         print(f"Topic {topic} created")
# #     except Exception as e:
# #         # Topic already exists will throw an error
# #         print(f"Topic {topic} could not be created: {e}")
        
# # =========================
# # Kafka Consumer & Producer
# # =========================

# consumer = Consumer({
#     'bootstrap.servers': 'kafka:9092',
#     'group.id': 'authorization-group',
#     'auto.offset.reset': 'earliest'
# })

# producer = Producer({
#     'bootstrap.servers': 'kafka:9092'
# })

# # Subscribe to 3 topics
# consumer.subscribe([
#     'medicine_creation.requests',
#     'factory_transaction.requests',
#     'stock_order.requests'
# ])

# print("Authorization Service Started...")

# # =========================
# # Main Loop
# # =========================

# while True:

#     msg = consumer.poll(1.0)

#     if msg is None:
#         continue

#     if msg.error():
#         print("Kafka error:", msg.error())
#         continue

#     topic = msg.topic()
#     value = msg.value()

#     if value is None:
#         continue

#     try:
#         data = json.loads(value.decode("utf-8"))
#     except Exception:
#         print("Invalid JSON received")
#         continue

#     print(f"Received from {topic}:", data)

#     # =========================
#     # Route by Topic
#     # =========================

#     if topic == "medicine_creation.requests":
#         allowed, reason = authorize_medicine_creation(data, cursor)
#         result_topic = "medicine_creation.results"

#     elif topic == "factory_transaction.requests":
#         allowed, reason = authorize_factory_transaction(data, cursor)
#         result_topic = "factory_transaction.results"

#     elif topic == "stock_order.requests":
#         allowed, reason = authorize_stock_order(data, cursor)
#         result_topic = "stock_order.results"

#     else:
#         continue

#     result = {
#         "authorized": allowed,
#         "reason": reason,
#         "data": data
#     }

#     producer.produce(
#         result_topic,
#         json.dumps(result).encode("utf-8")
#     )

#     producer.flush()

#     print(f"Sent result to {result_topic}")