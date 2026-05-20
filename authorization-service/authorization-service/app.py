import json
import time
import os
import csv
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

        # 1. Create tables safely
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS entities (
                entity_id VARCHAR(255) PRIMARY KEY,
                entity_type VARCHAR(50) NOT NULL,
                public_key TEXT NOT NULL
            );
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS nonces (
                id SERIAL PRIMARY KEY,
                entity_id VARCHAR(255) NOT NULL,
                nonce VARCHAR(255) NOT NULL,
                topic VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

        # 2. Automatically load keys from CSV if the database is empty
        cursor.execute("SELECT COUNT(*) FROM entities")
        if cursor.fetchone()[0] == 0:
            csv_path = './postgres/data_files/entities.csv'
            if os.path.exists(csv_path):
                print(f"Loading public keys from {csv_path}...", flush=True)
                with open(csv_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        cursor.execute(
                            "INSERT INTO entities (entity_id, entity_type, public_key) VALUES (%s, %s, %s) ON CONFLICT (entity_id) DO NOTHING",
                            (row.get('entity_id'), row.get('entity_type', row.get('role')), row.get('public_key'))
                        )
                conn.commit()
                print("Public keys loaded successfully.", flush=True)
            else:
                print(f"WARNING: {csv_path} not found. Database is empty, signatures will fail!", flush=True)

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
        print(sig_reason)
        publish(DEAD_LETTER_TOPIC, {
            #"authorized": False,
            #"reason": f"signature: {sig_reason}",
            "data": data
        })
        print(f"[{topic}] DEAD LETTER (signature)")
        continue


    # ─────────────────────────────────────────
    # 2. Nonce check (replay protection)
    # ─────────────────────────────────────────
    nonce_ok, nonce_reason = check_and_register_nonce(cursor, conn, topic ,data)

    if not nonce_ok:
        publish(result_topic, {
            #"authorized": False,
            #"reason": f"replay: {nonce_reason}",
            "data": data
        })
        print(f"[{topic}] REJECTED (nonce)")
        continue

    # ─────────────────────────────────────────
    # 3. Business authorization
    # ─────────────────────────────────────────
    allowed, reason = authorize_fn(data, cursor)

    publish(result_topic, {
        #"authorized": allowed,
        #"reason": reason,
        "data": data
    })

    print(f"[{topic}] {'ALLOWED' if allowed else 'DENIED'}: {reason}")
    producer.poll(0)




# import json, time
# import psycopg2
# from confluent_kafka import Consumer, Producer
# from confluent_kafka.admin import AdminClient

# from signature_service import verify_signature, get_signer_id
# from nonce_service import check_and_register_nonce
# DEAD_LETTER_TOPIC = "authorization.dead_letter"
# from authorization import (
#     authorize_medicine_creation,
#     authorize_factory_transaction,
#     authorize_stock_order,
#     authorize_pharmacy_order,           # add
#     authorize_stock_pharmacy_transfer,  # add
# )
# from prescription_service import authorize_prescription, authorize_dispensing

# # ── DB connection ────────────────────────────────────────────────────────────
# while True:
#     try:
#         conn = psycopg2.connect(
#             host="auth_postgres",
#             database="auth_db",
#             user="auth_user",
#             password="auth_pass"
#         )
#         print("Connected to PostgreSQL!", flush=True)
#         break
#     except psycopg2.OperationalError as e:
#         print(f"PostgreSQL not ready ({e}), retrying in 3s...")
#         time.sleep(3)

# cursor = conn.cursor()

# print("Waiting for Kafka...")

# while True:
#     try:
#         admin = AdminClient({'bootstrap.servers': 'kafka:9092'})
#         meta = admin.list_topics(timeout=5)
#         print("Kafka ready!")
#         break
#     except Exception:
#         print("Kafka not ready, retrying in 3 seconds...")
#         time.sleep(3)
# # ── Kafka ─────────────────────────────────────────────────────────────────────
# consumer = Consumer({
#     'bootstrap.servers': 'kafka:9092',
#     'group.id': 'authorization-group',
#     'auto.offset.reset': 'earliest'  ## to get the first in topics
# })

# producer = Producer({'bootstrap.servers': 'kafka:9092'})

# ALL_TOPICS = [
#     'medicine_creation.requests',
#     'factory_transaction.requests',
#     'stock_order.requests',
#     'pharmacy_order.requests',
#     'stock_pharmacy_txn.requests',
#     'dispensing.requests',
#     'prescription.requests',
# ]

# TOPIC_ROUTER = {
#     'medicine_creation.requests':   (authorize_medicine_creation,       'medicine_creation.results',   'medicine_creation'),
#     'factory_transaction.requests': (authorize_factory_transaction,      'factory_transaction.results', 'factory_txn'),
#     'stock_order.requests':         (authorize_stock_order,              'stock_order.results',         'stock_order'),
#     'pharmacy_order.requests':      (authorize_pharmacy_order,           'pharmacy_order.results',      'pharmacy_order'),
#     'stock_pharmacy_txn.requests':  (authorize_stock_pharmacy_transfer,  'stock_pharmacy_txn.results',  'stock_pharmacy_txn'),
#     'dispensing.requests':          (authorize_dispensing,               'dispensing.results',          'dispensing'),
#     'prescription.requests':        (authorize_prescription,             'prescription.results',        'prescription'),
# }
# consumer.subscribe(ALL_TOPICS)
# print("Authorization Service Started — listening on all 7 streams.")

# # ── Main loop ─────────────────────────────────────────────────────────────────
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
#         print("Invalid JSON")
#         continue

#     print(f"[{topic}] received message")

#     if topic not in TOPIC_ROUTER:
#         continue

#     authorize_fn, result_topic, stream_type = TOPIC_ROUTER[topic]
#     sender_id = get_signer_id(topic, data)

#     # Signature verification ──────────────────────────────────────
#     sig_valid, sig_reason = verify_signature(cursor, topic, data)
#     if not sig_valid:
#         producer.produce(DEAD_LETTER_TOPIC,msg.value())
#         producer.flush()
#         print(f"[{topic}] SENT ORIGINAL MESSAGE TO DEAD LETTER")
#         continue
#     # if not sig_valid:
#     #     result = {"authorized": False, "reason": f"signature: {sig_reason}", "data": data}
#     #     producer.produce(result_topic, json.dumps(result).encode()) ## will change to dead letter channel
#     #     producer.flush()
#     #     print(f"[{topic}] REJECTED (signature): {sig_reason}")
#     #     continue

#     #  Nonce / replay protection ────────────────────────────────────
#     nonce_ok, nonce_reason = check_and_register_nonce(cursor, conn, topic, data)
#     if not nonce_ok:
#         result = {"authorized": False, "reason": f"replay: {nonce_reason}", "data": data}
#         producer.produce(result_topic, json.dumps(result).encode())
#         producer.flush()
#         print(f"[{topic}] REJECTED (nonce): {nonce_reason}")
#         continue

#     # Business authorization ───────────────────────────────────────
#     allowed, reason = authorize_fn(data, cursor)

#     result = {"authorized": allowed, "reason": reason, "data": data}
#     producer.produce(result_topic, json.dumps(result).encode())
#     producer.flush()


#     print(f"[{topic}] {'ALLOWED' if allowed else 'DENIED'}: {reason}")
