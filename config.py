import psycopg2
import os
import time

def postgres_config():
    retries = 15
    delay = 5
    
    for attempt in range(retries):
        try:
            connection = psycopg2.connect(
                host=os.getenv('MYSQL_HOST', 'localhost'),
                database='mtsdb',
                user=os.getenv('MYSQL_USER', 'postgres'),
                password=os.getenv('MYSQL_PASSWORD', 'dummypassword'),
                port=os.getenv('DB_PORT', '5000')
            )
            connection.autocommit = True
            return connection
        except psycopg2.Error as err:
            print(f"Database connection failed: {err}. Retrying in {delay} seconds... ({attempt + 1}/{retries})")
            time.sleep(delay)
            
    raise Exception("Could not connect to PostgreSQL after several retries.")

def physician_producer_config():
     return {
        'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
        'client.id': 'physician-patient-prescription-stream'
     }

def pharmaceutical_consumer_config():
     return {
         'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
         'group.id': 'patient-prescription-consumer-group',
         "auto.offset.reset": "earliest"
     }

def pharmaceutical_producer_config():
    return {
        'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
        'client.id': 'pharmaceutical-patient-prescription-stream'
    }

def medicine_production_topic():
    return 'medicine_production'

def factory_transfers_topic():
    return 'factory_transfers'

def stock_orders_topic():
    return 'stock_orders'

def pharmacy_orders_topic():
    return 'pharmacy_orders'

def stock_transfers_topic():
    return 'stock_transfers'

def prescription_generation_topic():
    return 'patient-prescription-generation'

def prescription_dispensing_topic():
    return 'patient-prescription-dispensing'

def fraud_alerts_topic():
    return 'fraud_alerts'

def analytics_consumer_config():
     return {
         'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
         'group.id': 'analytics-consumer-group',
         "auto.offset.reset": "earliest"
     }