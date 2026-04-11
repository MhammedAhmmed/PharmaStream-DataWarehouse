import json
import random
import time
from confluent_kafka import Producer

producer = Producer({"bootstrap.servers": "localhost:9092"})

request_topics = [
    "medicine_creation.requests",
    "factory_transaction.requests",
    "stock_order.requests"
]

def random_medicine_event():
    return {
        "medicine_name": f"Med{random.randint(1,1000)}",
        "factory": f"Factory{random.randint(1,10)}",
        "serial_number": f"SN{random.randint(10000,99999)}",
        "production_date": "2026-04-09"
    }

def random_factory_transaction_event():
    return {
        "source_factory": f"Factory{random.randint(1,10)}",
        "target_medicine": f"Med{random.randint(1,1000)}",
        "quantity": random.randint(1,500),
        "target_stock": f"Stock{random.randint(1,5)}",
        "order_id": f"Order{random.randint(1000,9999)}"
    }

def random_stock_order_event():
    return {
        "stock": f"Stock{random.randint(1,5)}",
        "medicine_name": f"Med{random.randint(1,1000)}",
        "quantity": random.randint(1,300),
        "order_date": "2026-04-09",
        "order_id": f"Order{random.randint(1000,9999)}"
    }

def delivery_report(err, msg):
    if err:
        print(f"Delivery failed: {err}")
    else:
        print(f"Message delivered to {msg.topic()} [{msg.partition()}]")

if __name__ == "__main__":
    print("Starting test producer... Press Ctrl+C to stop")
    while True:
        event_type = random.choice(request_topics)
        
        if event_type == "medicine_creation.requests":
            event = random_medicine_event()
        elif event_type == "factory_transaction.requests":
            event = random_factory_transaction_event()
        elif event_type == "stock_order.requests":
            event = random_stock_order_event()

        producer.produce(event_type, json.dumps(event).encode("utf-8"), callback=delivery_report)
        producer.poll(0)  # Serve delivery reports
        time.sleep(0.5)