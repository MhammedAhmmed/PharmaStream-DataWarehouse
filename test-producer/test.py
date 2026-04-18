import json
import random
import time
import base64
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from confluent_kafka import Producer
# producer = Producer({"bootstrap.servers": "lpcalhost:9092"})

producer = Producer({"bootstrap.servers": "kafka:9092"})


# key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

with open("test_private_key.pem", "rb") as f:
    private_key = serialization.load_pem_private_key(f.read(), password=None)


def sign_message(payload: dict) -> str:
    body = json.dumps(
        {k: v for k, v in payload.items() if k != "sign"},
        sort_keys=True, separators=(",", ":")
    ).encode()
    signature = private_key.sign(
        body,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.MAX_LENGTH
        ),
        hashes.SHA256()
    )
    return base64.b64encode(signature).decode()


def make_nonce():
    return base64.b64encode(random.randbytes(24)).decode().replace("=", "")


def random_medicine_event():
    msg = {
        "medicine_name": f"Med{random.randint(1, 1000)}",
        "factory": "FAC-001",                           # must exist in entities.csv
        "serial_number": f"SN{random.randint(10000, 99999)}",
        "production_date": "2026-04-09",
        "nonce": make_nonce(),
    }
    msg["sign"] = sign_message(msg)
    return msg


def random_factory_transaction_event():
    msg = {
        "source_factory": "FAC-001",                   # must exist in entities.csv
        "target_medicine": f"Med{random.randint(1, 1000)}",
        "quantity": random.randint(1, 500),
        "target_stock": "STK-001",                     # must exist in entities.csv
        "order_id": f"ORD-{random.randint(10000, 99999)}",
        "date": "2026-04-09",
        "nonce": make_nonce(),
    }
    msg["sign"] = sign_message(msg)
    return msg


def random_stock_order_event():
    msg = {
        "stock": "STK-001",                            # must exist in entities.csv
        "medicine_name": f"Med{random.randint(1, 1000)}",
        "quantity": random.randint(1, 300),
        "order_date": "2026-04-09",
        "order_id": f"ORD-{random.randint(10000, 99999)}",
        "nonce": make_nonce(),
    }
    msg["sign"] = sign_message(msg)
    return msg


def delivery_report(err, msg):
    if err:
        print(f"Delivery failed: {err}")
    else:
        print(f"Delivered to {msg.topic()} [{msg.partition()}]")


REQUEST_TOPICS = [
    "medicine_creation.requests",
    "factory_transaction.requests",
    "stock_order.requests",
]

GENERATORS = {
    "medicine_creation.requests":   random_medicine_event,
    "factory_transaction.requests": random_factory_transaction_event,
    "stock_order.requests":         random_stock_order_event,
}

if __name__ == "__main__":
    print("Starting test producer... Press Ctrl+C to stop")
    while True:
        topic = random.choice(REQUEST_TOPICS)
        event = GENERATORS[topic]()
        producer.produce(
            topic,
            json.dumps(event).encode("utf-8"),
            callback=delivery_report
        )
        producer.poll(0)
        time.sleep(0.5)