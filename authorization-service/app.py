import json
import psycopg2
from confluent_kafka import Consumer, Producer
from confluent_kafka.admin import AdminClient, NewTopic

from authorization import (
    authorize_medicine_creation,
    authorize_factory_transaction,
    authorize_stock_order
)

# =========================
# PostgreSQL Connection
# =========================

import time

while True:
    try:
        conn = psycopg2.connect(
            host="postgres",
            database="auth_db",
            user="auth_user",
            password="auth_pass"
        )
        print("Connected to PostgreSQL!")
        break
    except psycopg2.OperationalError:
        print("PostgreSQL not ready, retrying in 3 seconds...")
        time.sleep(3)
        
cursor = conn.cursor()


# -----------------------------
# Kafka Admin Client
# -----------------------------

# admin_client = AdminClient({
#     "bootstrap.servers": "kafka:9092"
# })

# # -----------------------------
# # Topics to create
# # -----------------------------
# topics = [
#     "medicine_creation.requests",
#     "factory_transaction.requests",
#     "stock_order.requests",
#     "medicine_creation.results",
#     "factory_transaction.results",
#     "stock_order.results"
# ]

# # -----------------------------
# # Create topics
# # -----------------------------
# new_topics = [NewTopic(topic, num_partitions=1, replication_factor=1) for topic in topics]

# fs = admin_client.create_topics(new_topics)

# for topic, f in fs.items():
#     try:
#         f.result()  # Block until topic creation is complete
#         print(f"Topic {topic} created")
#     except Exception as e:
#         # Topic already exists will throw an error
#         print(f"Topic {topic} could not be created: {e}")
        
# =========================
# Kafka Consumer & Producer
# =========================

consumer = Consumer({
    'bootstrap.servers': 'kafka:9092',
    'group.id': 'authorization-group',
    'auto.offset.reset': 'earliest'
})

producer = Producer({
    'bootstrap.servers': 'kafka:9092'
})

# Subscribe to 3 topics
consumer.subscribe([
    'medicine_creation.requests',
    'factory_transaction.requests',
    'stock_order.requests'
])

print("Authorization Service Started...")

# =========================
# Main Loop
# =========================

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
        print("Invalid JSON received")
        continue

    print(f"Received from {topic}:", data)

    # =========================
    # Route by Topic
    # =========================

    if topic == "medicine_creation.requests":
        allowed, reason = authorize_medicine_creation(data, cursor)
        result_topic = "medicine_creation.results"

    elif topic == "factory_transaction.requests":
        allowed, reason = authorize_factory_transaction(data, cursor)
        result_topic = "factory_transaction.results"

    elif topic == "stock_order.requests":
        allowed, reason = authorize_stock_order(data, cursor)
        result_topic = "stock_order.results"

    else:
        continue

    result = {
        "authorized": allowed,
        "reason": reason,
        "data": data
    }

    producer.produce(
        result_topic,
        json.dumps(result).encode("utf-8")
    )

    producer.flush()

    print(f"Sent result to {result_topic}")