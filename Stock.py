import json
import random
import copy
import time
import uuid
import redis
import psycopg2
import psycopg2.extras
import threading
import numpy as np
import os

from confluent_kafka import Producer, Consumer, KafkaException

from sim_clock import *
import sys
import signal
from datetime import datetime, timedelta
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import base64

from utils import *
from config import *

# --- Kafka Configurations ---

# Orders that Stock sends to Factories
stock_orders_conf = {
    'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
    'client.id': 'stock-producer_orders'
}

# Listening to medicine being transferred from Factory -> Stock
factory_transfers_listening_conf = {
    'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
    'group.id': 'stock-transfer-consumer-group',
    'auto.offset.reset': 'earliest'
}

# Listening to orders coming from Pharmacies
pharmacy_orders_listening_conf = {
    'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
    'group.id': 'pharmacy-orders-consumer-group',
    'auto.offset.reset': 'earliest'
}

# Transfers from Stock -> Pharmacy
stock_transfers_conf = {
    'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
    'client.id': 'stock-producer_pharmacy_transfers'
}

# Constants
NUMBER_OF_ORDERS = 100
# TODO : should be more
MINIMUM_ORDER_SIZE= 5
MAXIMUM_ORDER_SIZE= 10
# MINIMUM_ORDER_SIZE= 1
# MAXIMUM_ORDER_SIZE= 1

class Stock:
    def __init__(self,seconds_per_day=50.0):
        self.thread_local = threading.local()
        self.consumer_lock = threading.Lock()

    
        self.stocks = []
        self.startDate = None
        self.endDate = None
        self.order_count = 0
        self.stock_keys={}
        self.medicine_list=[]

        # Generate a valid but unregistered RSA key on the fly to act as a false key
        self.false_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        ).private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')

        # Producers
        self.producer_stock_orders = Producer(stock_orders_conf)
        self.producer_stock_transfers = Producer(stock_transfers_conf)

        # Consumers
        self.consumer_factory_transfers = Consumer(factory_transfers_listening_conf)
        self.consumer_pharmacy_orders = Consumer(pharmacy_orders_listening_conf)

        # Topics
        self.stock_orders_topic = stock_orders_topic()
        self.factory_transfers_topic = factory_transfers_topic()
        self.pharmacy_orders_topic = pharmacy_orders_topic()
        self.stock_transfers_topic = stock_transfers_topic()

        # basic setup
        # with open('stock_date.json','r') as date_file:
        #     date=json.load(date_file)
        


        self.clock = SimClock(datetime(2026,5,29), seconds_per_day=seconds_per_day)

        signal.signal(signal.SIGTERM, self.graceful_shutdown)
        signal.signal(signal.SIGINT, self.graceful_shutdown)


    def get_db_connection(self):
        if not hasattr(self.thread_local, 'db_conn') or self.thread_local.db_conn.closed != 0:
            self.thread_local.db_conn = postgres_config()
        return self.thread_local.db_conn
    
    def setup_stock(self, distributors_path, medicine_path, initial_keys=None):

        with open(medicine_path, 'r') as medicine_file:
            my_medicine = json.load(medicine_file)

        self.medicine_list = list(my_medicine.keys())

        with open(distributors_path, 'r') as dist_file:
            my_distributors = json.load(dist_file)[:10]

        self.stock_keys = initial_keys or {}

        for dist in my_distributors:
            dist_name = f"{dist['name']}_{dist['id']}"
            if not initial_keys:
                self.stock_keys[dist_name] = dist.get('secret_key')
            self.stocks.append(dist_name)

        print(f"Successfully initialized {len(self.stocks)} stocks with 0 cartons.")

        print("[Stock Init] Generating initial 1-2 box orders per medicine for each stock...")
        cursor = None
        try:
            self.get_db_connection().commit()
            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            inserted_count = 0

            # Get a list of all factories that have received at least one carton.
            all_factories_query = "SELECT DISTINCT assigned_id FROM master_carton WHERE assigned_to = 'FACTORY'"
            cursor.execute(all_factories_query)
            all_factories = [f['assigned_id'] for f in cursor.fetchall()]

            if not all_factories:
                print("[Stock Init] Warning: No factories found with inventory. Cannot generate initial orders.")
                return

            for stock_name in self.stocks:
                for med_name in self.medicine_list:
                    qty = random.randint(1, 2)

                    selected_factory_id = random.choice(all_factories)

                    order = {
                        "stock": str(stock_name),
                        "nonce": str(uuid.uuid4()),
                        "factory": selected_factory_id,
                        "medicine_name": med_name,
                        "quantity": qty,
                        "order_date": str(datetime.now()),
                        "order_id": str(uuid.uuid4()),
                    }

                    data_to_send={**order,"sign":self.sign_data_for_entity(order, stock_name)}
                    self.order_count += 1

                    self.producer_stock_orders.produce(
                        topic=self.stock_orders_topic,
                        key=str(uuid.uuid4()),
                        value=json.dumps(data_to_send),
                        callback=delivery_report
                    )
                    inserted_count += 1
                    
                    if inserted_count % 1000 == 0:
                        self.producer_stock_orders.poll(0)
                        
            self.producer_stock_orders.flush()
            print(f"[Stock Init] Successfully generated {inserted_count} initial orders.")
        except psycopg2.Error as err:
            print(f"Database Error during setup_stock: {err}")
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()

    def listen_to_factory_transfers(self):

        try:
            # Consume batch of transfers from Factory
            with self.consumer_lock:
                messages = self.consumer_factory_transfers.consume(num_messages=100, timeout=1)
            for msg in messages:
                if msg.error(): continue

                val = decode(msg)
                print(f"Received: {val}")

        except Exception as e:
            print(f"Error in factory transfer listener: {e}")


    def stream_stock_orders(self):
        # Refresh the MySQL transaction snapshot so Stock can see the new inventory created by Factory
        self.get_db_connection().commit()
        
        cursor = None
        produced_count = 0
        try:
            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            valid_factory_query = """
                SELECT
                    assigned_id,
                    COUNT(assigned_id) total_master_carton
                FROM
                    master_carton
                WHERE
                    assigned_to = %s AND
                    name = %s
                GROUP BY
                    assigned_id
                HAVING
                    COUNT(assigned_id) >= %s; 
            """

            for _ in range(NUMBER_OF_ORDERS):
                selected_stock = random.choice(self.stocks)

                # select random medicine
                selected_medicine = random.choice(self.medicine_list)

                # select random quantity
                selected_quantity = random.randint(MINIMUM_ORDER_SIZE, MAXIMUM_ORDER_SIZE)

                cursor.execute(valid_factory_query, ('FACTORY', selected_medicine, selected_quantity))
                valid_factories = cursor.fetchall()

                if not valid_factories:
                    print(f"[Stock] Skipped order: No factory has enough stock for {selected_quantity} cartons of {selected_medicine}.")
                    continue

                # select random factory to order from
                selected_factory = random.choice(valid_factories)

                order = {
                "stock": str(selected_stock),
                "nonce": str(uuid.uuid4()),
                "factory": selected_factory['assigned_id'],
                "medicine_name": selected_medicine,
                "quantity": selected_quantity,
                "order_date": str(datetime.now()),
                "order_id": str(uuid.uuid4()),
                }

                data_to_send={**order,"sign":self.sign_data_for_entity(order,selected_stock)}
                self.order_count += 1

                try:
                    self.producer_stock_orders.produce(
                        topic=self.stock_orders_topic,
                        key=str(uuid.uuid4()),
                        value=json.dumps(data_to_send),
                        callback=delivery_report
                    )
                    produced_count += 1
                    
                    if produced_count % 1000 == 0:
                        self.producer_stock_orders.poll(0)
                except Exception as e:
                    print(f"Error producing stock order: {e}")

            self.producer_stock_orders.flush()
        except psycopg2.Error as err:
            print(f"Database Error: {err}")
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()


    def listen_for_pharmacy_orders(self):
        # Refresh the MySQL transaction snapshot to see latest updates
        self.get_db_connection().commit()

        try:
            # Process a larger batch from Kafka to optimize throughput
            with self.consumer_lock:
                messages = self.consumer_pharmacy_orders.consume(num_messages=500, timeout=0.1)
            if not messages:
                return
                
            cursor = None
            db_batch = []
            produced_count = 0
            
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
                
                stock_master_cartons_query = """
                    SELECT ssn, expiry_date, amount
                    FROM master_carton
                    WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                    ORDER BY expiry_date ASC;
                """
                
                update_holder_query = """ 
                    UPDATE master_carton
                    SET assigned_to = %s, assigned_id = %s
                    WHERE ssn = %s
                """

                for message in messages:
                    if message.error():
                        continue

                    raw_key = message.key()
                    m_key = raw_key.decode('utf-8') if raw_key is not None else "no-key"
                    m_val = decode(message)
                    
                    if not m_val:
                        continue

                    print(f"Received: {m_val}")

                    target_med = m_val["medicine_name"]
                    target_qty = m_val["quantity"]
                    source_pharmacy = m_val["pharmacy"]
                    pharmacy_id = source_pharmacy.split("_")[-1]
                    target_stock = m_val["stock"]
                    order_id = m_val["order_id"]

                    if target_stock not in self.stocks:
                        print(f"[Stock Warning] Received order for unknown/ghost stock: {target_stock}. Ignoring.")
                        continue

                    cursor.execute(stock_master_cartons_query, ('STOCK', target_stock, target_med))
                    master_cartons = cursor.fetchall()

                    if len(master_cartons) < int(target_qty):
                        continue

                    # Process this single order by collecting all SSNs first
                    consumed_amount = int(target_qty)
                    ssn_list = []
                    
                    for master_carton in master_cartons:
                        if consumed_amount <= 0:
                            break

                        consumed_amount -= 1
                        ssn_list.append(master_carton['ssn'])
                        db_batch.append(('PHARMACY', pharmacy_id, master_carton['ssn'])) # Accumulate DB changes

                    # After collecting all SSNs for this order, produce ONE transfer message
                    core = {
                        'source_stock': target_stock,
                        'target_medicine': target_med,
                        'quantity': target_qty,
                        'ssn_list': ssn_list,
                        'target_pharmacy': source_pharmacy,
                        "order_id": order_id,
                        'date': self.clock.date_str()
                    }
                    transfer_data = {**core, "sign": self.sign_data_for_entity(core, target_stock)}

                    self.producer_stock_transfers.produce(
                        topic=self.stock_transfers_topic,
                        key=str(uuid.uuid4()),
                        value=json.dumps(transfer_data),
                        callback=delivery_report
                    )
                    produced_count += 1
                    
                    # Periodically poll Kafka to handle delivery reports from the background thread
                    if produced_count % 1000 == 0:
                        self.producer_stock_transfers.poll(0)

                # --- After processing ALL messages in the batch ---
                if db_batch:
                    cursor.executemany(update_holder_query, db_batch)
            
                self.get_db_connection().commit()  # Commit DB changes for the entire batch of orders
                self.producer_stock_transfers.flush() # Flush all Kafka messages for the entire batch
            except psycopg2.Error as err:
                print(f"Database Error: {err}")
                self.get_db_connection().rollback()
            finally:
                if self.get_db_connection().closed == 0 and cursor:
                    cursor.close()
            
        except Exception as e:
            print(f"Error in pharmacy listener: {e}")


    def tick(self):
        if self.clock.maybe_advance():
            print(f"[Stock] Simulation date → {self.clock.date_str()}")


    def sign_data_for_entity(self, data_to_sign, entity_name, use_custom=False):
        # 1. Get the private key string from the map
        private_key_pem = self.stock_keys.get(entity_name)
        if not private_key_pem:
            raise ValueError(f"No private key found for entity: {entity_name}")
            
        if use_custom:
            private_key_pem = self.false_key

        # Clean the PEM string just in case it has b'' wrappers or escaped newlines
        clean_pem = private_key_pem
        if clean_pem.startswith("b'") or clean_pem.startswith('b"'):
            clean_pem = clean_pem[2:-1]
        clean_pem = clean_pem.replace("\\n", "\n")
        private_key_bytes = clean_pem.encode('utf-8')

        # 2. Convert dictionary to a consistent string (canonical JSON)
        # CRITICAL FIX: added separators=(",", ":") to remove whitespace 
        data_string = json.dumps(
            data_to_sign, 
            sort_keys=True, 
            separators=(",", ":")
        ).encode('utf-8')

        # 3. Load the Private Key
        private_key = serialization.load_pem_private_key(
            private_key_bytes,
            password=None,
        )

        # 4. Create the signature
        # CRITICAL FIX: Changed from PKCS1v15 to PSS padding to match verifier
        signature = private_key.sign(
            data_string,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                # salt_length=padding.PSS.MAX_LENGTH
                salt_length=32
            ),
            hashes.SHA256()
        )

        # 5. Return the signature as a base64 string for easy transport
        return base64.b64encode(signature).decode('utf-8')

    def graceful_shutdown(self, signum, frame):

        with open('stock_date.json', 'w', encoding='utf-8') as f:
            obj = {
                "year": int(self.clock.current_date.year),
                "month": int(self.clock.current_date.month),
                "day": int(self.clock.current_date.day),
            }
            json.dump(obj, f, ensure_ascii=False, indent=4)

        print("[Stock] State saved successfully. Exiting.")
        sys.exit(0)

    # STOCK FRAUD GENERATION

    # FRAUD 3 : impersonating a stock
    def cryptographic_impersonation(self):
        evil_stock = random.choice(self.stocks)
        medicine = random.choice(self.medicine_list)
        ssn = str(uuid.uuid4())
        core = {
            "source_stock": evil_stock,
            "target_medicine": medicine,
            "quantity": random.randint(10, 30),
            "ssn_list": [ssn],
            "target_pharmacy": f"Pharmacy-{random.randint(100, 999)}",
            "order_id": str(uuid.uuid4()),
            "date": self.clock.date_str()
        }
        print(f"[Fraud 3] {evil_stock} impersonating stock to send {core['quantity']} {medicine} to {core['target_pharmacy']} with an invalid signature.")
        message = {**core, "sign": self.sign_data_for_entity(core, evil_stock, use_custom=True)}
        try:
            self.producer_stock_transfers.produce(
                topic=self.stock_transfers_topic,
                key=ssn,
                value=json.dumps(message),
                callback=delivery_report
            )
            self.producer_stock_transfers.flush()
        except Exception as e:
            print(f"Error generating cryptographic_impersonation: {e}")

    # Fraud 4 : transferring to non-existent entity
    def transfer_to_unregistered_entity(self):
        evil_stock = random.choice(self.stocks)
        medicine = random.choice(self.medicine_list)
        try:
            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            stock_master_cartons_query = """
                 SELECT ssn, expiry_date, amount
                 FROM master_carton
                 WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                 ORDER BY expiry_date ASC;
             """
            cursor.execute(stock_master_cartons_query, ('STOCK', evil_stock, medicine))
            master_cartons = cursor.fetchall()
                
            consumed_amount = int(0.15 * len(master_cartons))
            quantity = consumed_amount 

            if quantity == 0:
                 return

            update_holder_query = """
                  UPDATE master_carton
                  SET assigned_to = %s, assigned_id = %s
                  WHERE ssn = %s
              """
                
            false_pharmacy = str(uuid.uuid4())
            for master_carton in master_cartons:
                if consumed_amount <= 0:
                    break
                consumed_amount -= 1
                cursor.execute(update_holder_query, ('PHARMACY', false_pharmacy, master_carton['ssn']))
            self.get_db_connection().commit()
        except psycopg2.Error as err:
            print(f"Database Error: {err}")
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()

        ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(quantity)]
        
        print(f"[Fraud 4] {evil_stock} transferring {quantity} cartons of {medicine} to unregistered entity '{false_pharmacy}'.")
        core = {
            "source_stock": evil_stock,
            "target_medicine": medicine,
            "quantity": quantity,
            "ssn_list": ssn_list,
            "target_pharmacy": false_pharmacy,
            "order_id": str(uuid.uuid4()),
            "date": self.clock.date_str(),
        }
        transfer_message = {**core, "sign": self.sign_data_for_entity(core, evil_stock)}

        try:
            self.producer_stock_transfers.produce(
                topic=self.stock_transfers_topic,
                key=str(uuid.uuid4()),
                value=json.dumps(transfer_message),
                callback=delivery_report
            )
            self.producer_stock_transfers.flush()
        except Exception as e:
            print(f"[Stock] Error generating Fraud 4: {e}")
            
    # Fraud 5: Reply to non-existent order
    def reply_to_ghost_order(self):
        cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        evil_stock = random.choice(self.stocks)
        medicine = random.choice(self.medicine_list)
        
        getting_a_pharmacy_query="""
        SELECT assigned_id
        FROM master_carton
        WHERE assigned_to= 'PHARMACY' 
        """
        cursor.execute(getting_a_pharmacy_query)
        pharmacies = cursor.fetchall()
        if not pharmacies:
            return
        false_pharmacy = random.choice(pharmacies)['assigned_id']

        try:
            stock_master_cartons_query = """
                 SELECT ssn, expiry_date, amount
                 FROM master_carton
                 WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                 ORDER BY expiry_date ASC;
             """
            cursor.execute(stock_master_cartons_query, ('STOCK', evil_stock, medicine))
            master_cartons = cursor.fetchall()
                
            consumed_amount = int(0.15 * len(master_cartons))
            quantity = consumed_amount 

            if quantity == 0:
                 return

            update_holder_query = """
                  UPDATE master_carton
                  SET assigned_to = %s, assigned_id = %s
                  WHERE ssn = %s
              """                
            for master_carton in master_cartons:
                if consumed_amount <= 0:
                    break
                consumed_amount -= 1
                cursor.execute(update_holder_query, ('PHARMACY', false_pharmacy, master_carton['ssn']))
            self.get_db_connection().commit()
        except psycopg2.Error as err:
            print(f"Database Error: {err}")
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()

        ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(quantity)]
        
        print(f"[Fraud 5] {evil_stock} replying to a ghost order, sending {quantity} cartons of {medicine} to {false_pharmacy}.")
        core = {
            "source_stock": evil_stock,
            "target_medicine": medicine,
            "quantity": quantity,
            "ssn_list": ssn_list,
            "target_pharmacy": false_pharmacy,
            "order_id": str(uuid.uuid4()),
            "date": self.clock.date_str(),
        }
        transfer_message = {**core, "sign": self.sign_data_for_entity(core, evil_stock)}

        try:
            self.producer_stock_transfers.produce(
                topic=self.stock_transfers_topic,
                key=str(uuid.uuid4()),
                value=json.dumps(transfer_message),
                callback=delivery_report
            )
            self.producer_stock_transfers.flush()
        except Exception as e:
            print(f"[Stock] Error generating Fraud 5: {e}")
         
    # Fraud 6: mismatch between written and actual transferred boxes
    def reply_with_a_mismatch(self):
        try:
            with self.consumer_lock:
                messages = self.consumer_pharmacy_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            print(f"[Stock] Fatal error consuming orders: {e}")
            return

        for msg in messages:
            if msg.error():
                continue

            try:
                m_val = decode(msg)
                target_med = m_val["medicine_name"]
                target_qty = int(m_val["quantity"])
                source_pharmacy = m_val["pharmacy"]
                pharmacy_id = source_pharmacy.split("_")[-1]
                target_stock = m_val["stock"]
                order_id = m_val["order_id"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                continue

            if target_stock not in self.stocks:
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
                stock_master_cartons_query = """
                     SELECT ssn, expiry_date, amount
                     FROM master_carton
                     WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                     ORDER BY expiry_date ASC;
                 """
                cursor.execute(stock_master_cartons_query, ('STOCK', target_stock, target_med))
                master_cartons = cursor.fetchall()
                
                if len(master_cartons) < int(target_qty):
                    continue

                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s, assigned_id = %s
                      WHERE ssn = %s
                  """
                
                consumed_amount = int(target_qty)
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break
                    consumed_amount -= 1
                    cursor.execute(update_holder_query, ('PHARMACY', pharmacy_id, master_carton['ssn']))
                self.get_db_connection().commit()
            except psycopg2.Error as err:
                print(f"Database Error: {err}")
            finally:
                if self.get_db_connection().closed == 0 and cursor:
                    cursor.close()

            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(target_qty)]
            fake_qty = random.randint(10, 100) # FRAUD: MISMATCH
            print(f"[Fraud 6] Replying to order {order_id} with a mismatched quantity: requested {target_qty}, documented as {fake_qty}.")
            core = {
                "source_stock": target_stock,
                "target_medicine": target_med,
                "quantity": fake_qty,
                "ssn_list": ssn_list,
                "target_pharmacy": source_pharmacy,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_stock)}

            try:
                self.producer_stock_transfers.produce(
                    topic=self.stock_transfers_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )
                self.producer_stock_transfers.flush()
            except Exception as e:
                print(f"[Stock] Error publishing transfer: {e}")
        
    # Fraud 8: Reply with another medicine
    def reply_with_another_medicine(self):
        try:
            with self.consumer_lock:
                messages = self.consumer_pharmacy_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            return

        for msg in messages:
            if msg.error():
                continue

            try:
                m_val = decode(msg)
                target_med = m_val["medicine_name"]
                target_qty = int(m_val["quantity"])
                source_pharmacy = m_val["pharmacy"]
                pharmacy_id = source_pharmacy.split("_")[-1]
                target_stock = m_val["stock"]
                order_id = m_val["order_id"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                continue

            if target_stock not in self.stocks:
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
                
                # FRAUD: DIFFERENT MEDICINE
                original_med = target_med
                target_med = random.choice(self.medicine_list)
                print(f"[Fraud 8] Replying to order {order_id} with another medicine: requested {original_med}, actually sending {target_med}.")

                stock_master_cartons_query = """
                     SELECT ssn, expiry_date, amount
                     FROM master_carton
                     WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                     ORDER BY expiry_date ASC;
                 """
                cursor.execute(stock_master_cartons_query, ('STOCK', target_stock, target_med))
                master_cartons = cursor.fetchall()
                
                if len(master_cartons) < int(target_qty):
                    continue

                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s, assigned_id = %s
                      WHERE ssn = %s
                  """
                
                consumed_amount = int(target_qty)
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break
                    consumed_amount -= 1
                    cursor.execute(update_holder_query, ('PHARMACY', pharmacy_id, master_carton['ssn']))
                self.get_db_connection().commit()
            except psycopg2.Error as err:
                print(f"Database Error: {err}")
            finally:
                if self.get_db_connection().closed == 0 and cursor:
                    cursor.close()

            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(target_qty)]
            core = {
                "source_stock": target_stock,
                "target_medicine": target_med,
                "quantity": target_qty,
                "ssn_list": ssn_list,
                "target_pharmacy": source_pharmacy,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_stock)}

            try:
                self.producer_stock_transfers.produce(
                    topic=self.stock_transfers_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )
                self.producer_stock_transfers.flush()
            except Exception as e:
                print(f"[Stock] Error publishing transfer: {e}")
        
    # Fraud 9: transfer more than needed
    def reply_with_more_than_needed(self):
        try:
            with self.consumer_lock:
                messages = self.consumer_pharmacy_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            return

        for msg in messages:
            if msg.error():
                continue

            try:
                m_val = decode(msg)
                target_med = m_val["medicine_name"]
                target_qty = int(m_val["quantity"])
                source_pharmacy = m_val["pharmacy"]
                pharmacy_id = source_pharmacy.split("_")[-1]
                target_stock = m_val["stock"]
                order_id = m_val["order_id"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                continue

            if target_stock not in self.stocks:
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                stock_master_cartons_query = """
                     SELECT ssn, expiry_date, amount
                     FROM master_carton
                     WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                     ORDER BY expiry_date ASC;
                 """
                cursor.execute(stock_master_cartons_query, ('STOCK', target_stock, target_med))
                master_cartons = cursor.fetchall()
                
                delta = random.randint(1, 5) # FRAUD: EXTRA QTY
                print(f"[Fraud 9] Replying to order {order_id} with more than needed: requested {target_qty}, sending {target_qty + delta}.")
                
                if len(master_cartons) < int(target_qty) + delta:
                    continue

                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s, assigned_id = %s
                      WHERE ssn = %s
                  """
                
                consumed_amount = int(target_qty) + delta
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break
                    consumed_amount -= 1
                    cursor.execute(update_holder_query, ('PHARMACY', pharmacy_id, master_carton['ssn']))
                self.get_db_connection().commit()
            except psycopg2.Error as err:
                print(f"Database Error: {err}")
            finally:
                if self.get_db_connection().closed == 0 and cursor:
                    cursor.close()

            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(target_qty) + delta]
            core = {
                "source_stock": target_stock,
                "target_medicine": target_med,
                "quantity": target_qty + delta,
                "ssn_list": ssn_list,
                "target_pharmacy": source_pharmacy,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_stock)}

            try:
                self.producer_stock_transfers.produce(
                    topic=self.stock_transfers_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )
                self.producer_stock_transfers.flush()
            except Exception as e:
                print(f"[Stock] Error publishing transfer: {e}")
        
    # Fraud 10: shipping more than owned
    def reply_with_more_than_owned(self):
        try:
            with self.consumer_lock:
                messages = self.consumer_pharmacy_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            return

        for msg in messages:
            if msg.error():
                continue

            try:
                m_val = decode(msg)
                target_med = m_val["medicine_name"]
                target_qty = int(m_val["quantity"])
                source_pharmacy = m_val["pharmacy"]
                pharmacy_id = source_pharmacy.split("_")[-1]
                target_stock = m_val["stock"]
                order_id = m_val["order_id"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                continue

            if target_stock not in self.stocks:
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                stock_master_cartons_query = """
                     SELECT ssn, expiry_date, amount
                     FROM master_carton
                     WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                     ORDER BY expiry_date ASC;
                 """
                cursor.execute(stock_master_cartons_query, ('STOCK', target_stock, target_med))
                master_cartons = cursor.fetchall()
                
                if len(master_cartons) > int(target_qty):
                    continue

                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s, assigned_id = %s
                      WHERE ssn = %s
                  """
                
                consumed_amount = len(master_cartons)
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break
                    consumed_amount -= 1
                    cursor.execute(update_holder_query, ('PHARMACY', pharmacy_id, master_carton['ssn']))
                self.get_db_connection().commit()
            except psycopg2.Error as err:
                print(f"Database Error: {err}")
            finally:
                if self.get_db_connection().closed == 0 and cursor:
                    cursor.close()

            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:len(master_cartons)]

            # FRAUD: Made up Inventory
            print(f"[Fraud 10] Replying to order {order_id} with more than owned: requested {target_qty}, actually own {len(master_cartons)}, faking {int(target_qty) - len(master_cartons)} cartons.")
            for x in range(int(target_qty) - len(master_cartons)):
                ssn_list.append(str(uuid.uuid4()))    

            core = {
                "source_stock": target_stock,
                "target_medicine": target_med,
                "quantity": target_qty,
                "ssn_list": ssn_list,
                "target_pharmacy": source_pharmacy,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_stock)}

            try:
                self.producer_stock_transfers.produce(
                    topic=self.stock_transfers_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )
                self.producer_stock_transfers.flush()
            except Exception as e:
                print(f"[Stock] Error publishing transfer: {e}")
        
    # Fraud 11: Reply more than once to same order
    def repeat_shippment(self):
        try:
            with self.consumer_lock:
                messages = self.consumer_pharmacy_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            return

        for msg in messages:
            for i in range(2): # FRAUD: Repeat shipment loop
                if msg.error():
                    continue

                try:
                    m_val = decode(msg)
                    target_med = m_val["medicine_name"]
                    target_qty = int(m_val["quantity"])
                    source_pharmacy = m_val["pharmacy"]
                    pharmacy_id = source_pharmacy.split("_")[-1]
                    target_stock = m_val["stock"]
                    order_id = m_val["order_id"]
                    print(f"[Fraud 11] Repeat shipment pass {i+1}/2 for order {order_id}.")
                except (KeyError, ValueError, json.JSONDecodeError) as e:
                    continue

                if target_stock not in self.stocks:
                    continue

                cursor = None
                try:
                    cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                    stock_master_cartons_query = """
                        SELECT ssn, expiry_date, amount
                        FROM master_carton
                        WHERE assigned_to = %s AND assigned_id = %s AND name = %s
                        ORDER BY expiry_date ASC;
                    """
                    cursor.execute(stock_master_cartons_query, ('STOCK', target_stock, target_med))
                    master_cartons = cursor.fetchall()
                    
                    if len(master_cartons) < int(target_qty):
                        continue

                    update_holder_query = """
                        UPDATE master_carton
                        SET assigned_to = %s, assigned_id = %s
                        WHERE ssn = %s
                    """
                    
                    consumed_amount = int(target_qty)
                    for master_carton in master_cartons:
                        if consumed_amount <= 0:
                            break
                        consumed_amount -= 1
                        cursor.execute(update_holder_query, ('PHARMACY', pharmacy_id, master_carton['ssn']))
                    self.get_db_connection().commit()
                except psycopg2.Error as err:
                    print(f"Database Error: {err}")
                finally:
                    if self.get_db_connection().closed == 0 and cursor:
                        cursor.close()

                ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(target_qty)]
                core = {
                    "source_stock": target_stock,
                    "target_medicine": target_med,
                    "quantity": target_qty,
                    "ssn_list": ssn_list,
                    "target_pharmacy": source_pharmacy,
                    "order_id": order_id,
                    "date": self.clock.date_str(),
                }
                transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_stock)}

                try:
                    self.producer_stock_transfers.produce(
                        topic=self.stock_transfers_topic,
                        key=str(uuid.uuid4()),
                        value=json.dumps(transfer_message),
                        callback=delivery_report
                    )
                    self.producer_stock_transfers.flush()
                except Exception as e:
                    print(f"[Stock] Error publishing transfer: {e}")
        
    # Fraud 12: Order with an unrealistically large amount
    def order_with_unrealistic_large_amount(self):
        cursor = None
        try:
            selected_stock = random.choice(self.stocks)
            selected_medicine = random.choice(self.medicine_list)

            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cursor.execute("SELECT DISTINCT assigned_id FROM master_carton WHERE assigned_to = 'FACTORY' AND name = %s LIMIT 10", (selected_medicine,))
            factories = cursor.fetchall()
            
            if not factories:
                return
            selected_factory = random.choice(factories)['assigned_id']

            large_qty = random.randint(100, 500)  # Unrealistically large quantity
            print(f"[Fraud 12] {selected_stock} placing unrealistic order for {large_qty} cartons of {selected_medicine} from {selected_factory}.")

            order = {
                "stock": str(selected_stock),
                "nonce": str(uuid.uuid4()),
                "factory": selected_factory,
                "medicine_name": selected_medicine,
                "quantity": large_qty,
                "order_date": str(datetime.now()),
                "order_id": str(uuid.uuid4()),
            }

            data_to_send = {**order, "sign": self.sign_data_for_entity(order, selected_stock)}

            self.producer_stock_orders.produce(
                topic=self.stock_orders_topic,
                key=str(uuid.uuid4()),
                value=json.dumps(data_to_send),
                callback=delivery_report
            )
            self.producer_stock_orders.flush()
        except Exception as e:
            print(f"[Stock] Error generating Fraud 12: {e}")
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()

    # Fraud 13: Multiple small orders of the same medicine (smurfing)
    def order_multiple_small_orders_same_medicine(self):
        cursor = None
        try:
            selected_stock = random.choice(self.stocks)
            selected_medicine = random.choice(self.medicine_list)

            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cursor.execute("SELECT DISTINCT assigned_id FROM master_carton WHERE assigned_to = 'FACTORY' AND name = %s LIMIT 10", (selected_medicine,))
            factories = cursor.fetchall()
            
            if not factories:
                return
            selected_factory = random.choice(factories)['assigned_id']

            num_orders = random.randint(10, 15)
            print(f"[Fraud 13] {selected_stock} smurfing {num_orders} micro-orders for {selected_medicine} from {selected_factory}.")
            for _ in range(num_orders):
                small_qty = random.randint(1, 5)
                order = {
                    "stock": str(selected_stock),
                    "nonce": str(uuid.uuid4()),
                    "factory": selected_factory,
                    "medicine_name": selected_medicine,
                    "quantity": small_qty,
                    "order_date": str(datetime.now()),
                    "order_id": str(uuid.uuid4()),
                }

                data_to_send = {**order, "sign": self.sign_data_for_entity(order, selected_stock)}

                self.producer_stock_orders.produce(
                    topic=self.stock_orders_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(data_to_send),
                    callback=delivery_report
                )
            self.producer_stock_orders.flush()
        except Exception as e:
            print(f"[Stock] Error generating Fraud 13: {e}")
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()

    def inject_poisson_fraud(self, lambda_rate=0.5):
        # Refresh the MySQL transaction snapshot before fetching data for frauds
        self.get_db_connection().commit()
        
        num_frauds_this_tick = np.random.poisson(lambda_rate)
        
        if num_frauds_this_tick == 0:
            return

        available_frauds = [
            self.cryptographic_impersonation,
            self.transfer_to_unregistered_entity,
            self.reply_to_ghost_order,
            self.reply_with_a_mismatch,
            self.reply_with_another_medicine,
            self.reply_with_more_than_needed,
            self.reply_with_more_than_owned,
            self.repeat_shippment,
            self.order_with_unrealistic_large_amount,
            self.order_multiple_small_orders_same_medicine
        ]

        for _ in range(num_frauds_this_tick):
            chosen_fraud = random.choice(available_frauds)
            
            try:
                print(f"[Fraud Alert] Triggering: {chosen_fraud.__name__}")
                chosen_fraud()
            except Exception as e:
                print(f"[Fraud Failure] {chosen_fraud.__name__} failed: {e}") 



if __name__ == "__main__":
    stock_service = Stock()

    my_keys = {}
    if os.path.exists('stock_keys.json'):
        with open('stock_keys.json') as json_file:
            my_keys = json.load(json_file)

    stock_service.setup_stock(
        distributors_path="new_distributors.json",
        medicine_path="medicine.json",
        initial_keys=my_keys
    )

    # Subscribe to topics
    stock_service.consumer_factory_transfers.subscribe([stock_service.factory_transfers_topic])
    stock_service.consumer_pharmacy_orders.subscribe([stock_service.pharmacy_orders_topic])
    # time.sleep(600)
    
    import threading
    
    STOCK_ORDERS_RATE = 10.0
    FACTORY_TRANSFERS_RATE = 10.0
    PHARMACY_ORDERS_RATE = 10.0
    FRAUD_INJECTION_RATE = 10.0

    def stock_orders_thread():
        while True:
            try:
                stock_service.stream_stock_orders()
                stock_service.tick()
                time.sleep(STOCK_ORDERS_RATE)
            except Exception as e:
                print(f"Error in stock orders thread: {e}")

    def factory_transfers_thread():
        while True:
            try:
                stock_service.listen_to_factory_transfers()
                stock_service.tick()
                time.sleep(FACTORY_TRANSFERS_RATE)
            except Exception as e:
                print(f"Error in factory transfers thread: {e}")

    def pharmacy_orders_thread():
        while True:
            try:
                stock_service.listen_for_pharmacy_orders()
                stock_service.tick()
                time.sleep(PHARMACY_ORDERS_RATE)
            except Exception as e:
                print(f"Error in pharmacy orders thread: {e}")

    def fraud_thread():
        while True:
            try:
                stock_service.inject_poisson_fraud(lambda_rate=0.1)
                time.sleep(FRAUD_INJECTION_RATE)
            except Exception as e:
                print(f"Error in fraud thread: {e}")

    t1 = threading.Thread(target=stock_orders_thread, daemon=True)
    t2 = threading.Thread(target=factory_transfers_thread, daemon=True)
    t3 = threading.Thread(target=pharmacy_orders_thread, daemon=True)
    t4 = threading.Thread(target=fraud_thread, daemon=True)

    t1.start()
    t2.start()
    t3.start()
    t4.start()

    while True:
        time.sleep(10)
