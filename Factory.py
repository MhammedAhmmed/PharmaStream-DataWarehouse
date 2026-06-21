from confluent_kafka import Producer, Consumer
import uuid
import math
import random
import json
import base64
import os
from datetime import datetime, timedelta
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import psycopg2
import psycopg2.extras
import threading
from sim_clock import SimClock
import signal
import time
import sys
from utils import *
from config import *
import numpy as np

BATCH_MIN = 250          # Minimum boxes produced per medicine per round
BATCH_MAX = 1000         # Maximum boxes produced per medicine per round
EXPIRY_MIN_DAYS = 90   # Shortest shelf life
EXPIRY_MAX_DAYS = 730  # Longest shelf life (2 years)

medicine_production_conf = {
    'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
    'client.id': 'factory-producer_medicine_stream'
}

orders_listening_conf = {
    'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
    'group.id': 'stock-orders-consumer-group',
    'auto.offset.reset': 'earliest'  # Start from the beginning if no offset exists
}

medicine_transferring_conf = {
    'bootstrap.servers': os.getenv('KAFKA_HOST', 'localhost:9092'),
    'client.id': 'factory_medicine-transferring'
}

class Factory:
    def __init__(self,seconds_per_day=50.0):

        # needed data for fraud generation

        self.reused_serial_number=None
        # Generate a valid but unregistered RSA key on the fly to act as a false key
        self.false_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        ).private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')

        self.thread_local = threading.local()
        self.consumer_lock = threading.Lock()


        self.factories = {}
        self.keys={}
        self.boxesSerial=0
        self.producer_medicine_stream = Producer(medicine_production_conf)
        self.consumer_orders = Consumer(orders_listening_conf)
        self.producer_medicine_transferring = Producer(medicine_transferring_conf)

        self.clock = SimClock(datetime(2026,5,29), seconds_per_day=seconds_per_day)
        self.medicine_producing_topic = medicine_production_topic()
        self.medicine_transferring_topic = factory_transfers_topic()
        self.orders_listening_topic = stock_orders_topic()

        signal.signal(signal.SIGTERM, self.graceful_shutdown)
        signal.signal(signal.SIGINT, self.graceful_shutdown)

    
    def get_db_connection(self):
        if not hasattr(self.thread_local, 'db_conn') or self.thread_local.db_conn.closed != 0:
            self.thread_local.db_conn = postgres_config()
        return self.thread_local.db_conn



    def setup_factories(self, factories_path, medicine_path, first_time=False, initial_state=None, initial_keys=None):
        self.keys = initial_keys
        
        # ---------------------------------------------------------
        # 1. READ EXISTING STATE (first_time = False)
        # ---------------------------------------------------------
        if not first_time:
            if initial_state is not None:
                for factory_name, meds in initial_state:
                    self.factories[factory_name] = list(meds.keys())
            return

        # 2. INITIALIZE FROM SCRATCH (first_time = True)
        
        with open(factories_path, 'r') as factories_file:
            my_factories = json.load(factories_file)[:10]

        with open(medicine_path, 'r') as medicine_file:
            my_medicines = json.load(medicine_file)
            medicine_names = list(my_medicines.keys())
            medicine_names_set = set(medicine_names)
            target_set = set()

        # Phase A: Randomize and distribute base medicines
        for factory in my_factories:
            factory_name = f"{factory['name']}_{factory['id']}"
            chosen_meds = random.sample(medicine_names, random.randint(4, 7))
            
            for med in chosen_meds:
                target_set.add(med)

            self.factories[factory_name] = chosen_meds

        # Phase B: Distribute any remaining, unassigned medicines evenly
        remaining_meds = list(medicine_names_set.difference(target_set))
        portion = math.ceil(len(remaining_meds) / len(my_factories)) if len(my_factories) > 0 else 0
        med_idx = 0

        for factory in my_factories:
            factory_name = f"{factory['name']}_{factory['id']}"
            for _ in range(portion):
                if med_idx < len(remaining_meds):
                    med_name = remaining_meds[med_idx]
                    self.factories[factory_name].append(med_name)
                    med_idx += 1

        # Phase C: Initialize Database and Kafka Stream
        cursor = None
        try:
            cursor = self.get_db_connection().cursor()
            inserted_count = 0
            today = self.clock.date_str()

            query = """
                    INSERT INTO master_carton
                        (ssn, name, assigned_to, assigned_id, expiry_date, amount)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """
            db_batch = []
            BATCH_SIZE = 1000

            # Loop over all distributed factories and their newly assigned medicines
            for factory_name, meds in self.factories.items():
                print(f"[Factory Init] Generating inventory for {factory_name}...")
                for med_name in meds:

                    # Generate a large number of cartons for each medicine
                    carton_qty = random.randint(50, 100)

                    for _ in range(carton_qty):
                        ssn = str(uuid.uuid4())
                        
                        # Use sim_clock for expiry dates as per your stream logic
                        # Assuming EXPIRY_MIN_DAYS (180) and EXPIRY_MAX_DAYS (730) equivalents
                        expiry_days = random.randint(180, 730)
                        expiry = (self.clock.current_date + timedelta(days=expiry_days)).strftime("%Y-%m-%d")
                        
                        # Random stock amount per carton
                        quantity = random.randint(50, 100)

                        # The signable core
                        core = {
                            "medicine_name": med_name,
                            "factory": factory_name,
                            "serial_number": ssn,
                            "production_date": today,
                            "expiry_date": expiry,
                            "quantity": quantity
                        }
                        
                        # Attach signature
                        message = {**core, "sign": self.sign_data_for_entity(core, factory_name)}

                        # 1. Accumulate for MySQL executemany
                        db_batch.append((ssn, med_name, 'FACTORY', factory_name, expiry, quantity))

                        # 2. Push to Kafka stream
                        try:
                            self.producer_medicine_stream.produce(
                                topic=self.medicine_producing_topic,
                                key=ssn,
                                value=json.dumps(message),
                                callback=delivery_report  # Assumes delivery_report is accessible in scope
                            )
                        except Exception as e:
                            print(f"[Factory Init] Error producing medicine message: {e}")

                        # Update counters
                        self.boxesSerial += 1
                        inserted_count += 1
                        
                        # Execute DB batch and poll Kafka periodically
                        if inserted_count % BATCH_SIZE == 0:
                            cursor.executemany(query, db_batch)
                            db_batch.clear()
                            self.producer_medicine_stream.poll(0)
                            print(ssn)

            # Insert any remaining records in the DB batch
            if db_batch:
                cursor.executemany(query, db_batch)
                db_batch.clear()

            # Commit the DB transaction entirely
            self.get_db_connection().commit()
            
            # Flush the Kafka stream ONCE at the end for massive performance boost
            self.producer_medicine_stream.flush()
            
            print(f"[Factory Init] Successfully generated and streamed {inserted_count} total cartons across all factories (date: {today}).")

        except psycopg2.Error as err:
            print(f"Database Error: {err}")
            self.get_db_connection().rollback()  # Revert DB changes if anything fails
        finally:
            if cursor is not None:
                cursor.close()
            # Tear down the main thread's connection since setup is done
            if hasattr(self.thread_local, 'db_conn'):
                self.thread_local.db_conn.close()
                del self.thread_local.db_conn
    def stream_medicine_generation(self):
        cursor= None
        try:
            cursor = self.get_db_connection().cursor()

            today = self.clock.date_str()
            produced_count = 0

            query = """
                    INSERT INTO master_carton
                        (ssn, name, assigned_to, assigned_id, expiry_date, amount)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """
            db_batch = []
            BATCH_SIZE = 1000

            for factory_name, medicines in self.factories.items():
                for med in medicines:
                    batch_size = random.randint(BATCH_MIN, BATCH_MAX)

                    for _ in range(batch_size):
                        ssn = str(uuid.uuid4())

                        if produced_count%100==0:
                            print(ssn)

                        self.reused_serial_number=ssn
                        expiry = (
                                self.clock.current_date
                                + timedelta(days=random.randint(EXPIRY_MIN_DAYS, EXPIRY_MAX_DAYS))
                        ).strftime("%Y-%m-%d")

                        # Random quantity
                        quantity = random.randint(50, 100)

                        # The signable core — contains all fields that need integrity protection.
                        core = {
                            "medicine_name": med,
                            "factory": factory_name,
                            "serial_number": ssn,
                            "production_date": today,
                            "expiry_date": expiry,
                            "quantity": quantity
                        }
                        message = {**core, "sign": self.sign_data_for_entity(core,factory_name)}

                        db_batch.append((ssn, med, 'FACTORY', factory_name, expiry, quantity))

                        try:
                            self.producer_medicine_stream.produce(
                                topic=self.medicine_producing_topic,
                                key=ssn,
                                value=json.dumps(message),
                                callback=delivery_report
                            )

                            
                        except Exception as e:
                            print(f"[Factory] Error producing medicine message: {e}")

                        self.boxesSerial += 1
                        produced_count += 1
                    
                        if produced_count % BATCH_SIZE == 0:
                            cursor.executemany(query, db_batch)
                            db_batch.clear()
                            self.producer_medicine_stream.poll(0)
            
            if db_batch:
                cursor.executemany(query, db_batch)
                db_batch.clear()

            self.producer_medicine_stream.flush()
            self.get_db_connection().commit()


            print(f"[Factory] Produced {produced_count} boxes across all lines (date: {today}).")
        except psycopg2.Error as err:
            print(f"Database Error: {err}")

        finally:
            if self.get_db_connection().closed == 0:
                cursor.close()


    def listen_for_orders(self) -> None:
        print("[Factory] Listening for incoming orders...")
        try:
            with self.consumer_lock:
                messages = self.consumer_orders.consume(num_messages=500, timeout=0.5)
        except Exception as e:
            print(f"[Factory] Fatal error consuming orders: {e}")
            return

        for msg in messages:
            if msg.error():
                print(f"[Factory] Consumer error: {msg.error()}")
                continue

            try:
                value = decode(msg)
                medicine = value["medicine_name"]
                quantity = int(value["quantity"])
                source_stock = value["stock"]
                order_id = value["order_id"]
                target_factory = value["factory"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                print(f"[Factory] Malformed order message — skipping: {e}")
                continue

            if target_factory not in self.factories:
                print(f"[Factory] Order {order_id}: unknown factory '{target_factory}' — skipping.")
                continue

            if medicine not in self.factories[target_factory]:
                print(f"[Factory] Order {order_id}: '{target_factory}' does not produce '{medicine}' — skipping.")
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                stock_master_cartons_query = """
                     SELECT ssn,
                            expiry_date,
                            amount
                     FROM master_carton
                     WHERE assigned_to = %s
                       AND assigned_id = %s
                       AND name = %s
                     ORDER BY expiry_date ASC;
                 """

                cursor.execute(stock_master_cartons_query, ('FACTORY', target_factory, medicine))
                master_cartons = cursor.fetchall()
                
                if len(master_cartons)< int(quantity):
                    continue

                # update holder of master carton
                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s,
                          assigned_id = %s
                      WHERE ssn = %s
                  """
                

                
                consumed_amount = int(quantity)
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break

                    consumed_amount -= 1
                    # update in master_carton table
                    cursor.execute(update_holder_query, ('STOCK', source_stock, master_carton['ssn']))

                self.get_db_connection().commit()

            except psycopg2.Error as err:
                print(f"Database Error: {err}")

            finally:
                if self.get_db_connection().closed == 0:
                    cursor.close()

            # transfer to stock
            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(quantity)]
            core = {
                "source_factory": target_factory,
                "target_medicine": medicine,
                "quantity": quantity,
                'ssn_list': ssn_list,
                "target_stock": source_stock,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_factory)}

            try:
                self.producer_medicine_transferring.produce(
                    topic=self.medicine_transferring_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )

                self.producer_medicine_transferring.flush()
            except Exception as e:
                print(f"[Factory] Error publishing transfer for order {order_id}: {e}")
            # else:
            #     print(f"[Factory] Order {order_id} failed: Insufficient stock for {medicine} at {target_factory}.")




    def tick(self) -> None:
        if self.clock.maybe_advance():
            print(f"[Factory] Simulation date → {self.clock.date_str()}")

    _KEY_CACHE = {}

    def sign_data_for_entity(self, data_to_sign, entity_name, use_custom=False):
        # 1. Get the private key string from the map
        private_key_pem = self.keys.get(entity_name)
        if not private_key_pem:
            raise ValueError(f"No private key found for entity: {entity_name}")
        
        if use_custom:
            private_key_pem = self.false_key

        # Clean the PEM string just in case it has b'' wrappers or escaped newlines
        clean_pem = private_key_pem
        if clean_pem.startswith("b'") or clean_pem.startswith('b"'):
            clean_pem = clean_pem[2:-1]
        clean_pem = clean_pem.replace("\\n", "\n")

        # 2. Convert dictionary to a consistent string (canonical JSON)
        # CRITICAL FIX: Added separators=(",", ":") to eliminate spaces, matching the verifier
        data_string = json.dumps(
            data_to_sign, 
            sort_keys=True, 
            separators=(",", ":")
        ).encode('utf-8')

        if clean_pem in self._KEY_CACHE:
            private_key = self._KEY_CACHE[clean_pem]
        else:
            private_key_bytes = clean_pem.encode('utf-8')
            # 3. Load the Private Key
            private_key = serialization.load_pem_private_key(
                private_key_bytes,
                password=None,
            )
            self._KEY_CACHE[clean_pem] = private_key

        # 4. Create the signature
        # CRITICAL FIX: Changed PKCS1v15 to PSS padding to match the verifier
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
        print("\n[Factory] Graceful shutdown initiated. Fetching state from Redis...")
        
       
        with open('factories_to_read.json', 'w', encoding='utf-8') as f:
            json.dump(self.factories, f, ensure_ascii=False, indent=4)

        # 2. Save the simulation date AND the last boxesSerial
        with open('factory_date.json', 'w', encoding='utf-8') as f:
            obj = {
                "year": int(self.clock.current_date.year),
                "month": int(self.clock.current_date.month),
                "day": int(self.clock.current_date.day),
            }
            json.dump(obj, f, ensure_ascii=False, indent=4)

        print("[Factory] State saved successfully. Exiting.")
        sys.exit(0)



    # FACTORY FRAUD GENERATION

    # FRAUD 1: Reusing a Box serial Number

    def reuse_box_serial(self):
        
        evil_factory=random.choice(list(self.factories.keys()))
        core = {
                "medicine_name": random.choice(self.factories[evil_factory]),
                "factory": evil_factory,
                "serial_number": self.reused_serial_number,
                "production_date":self.clock.date_str() ,
                "expiry_date": (
                                self.clock.current_date
                                + timedelta(days=random.randint(EXPIRY_MIN_DAYS, EXPIRY_MAX_DAYS))
                        ).strftime("%Y-%m-%d"),
                "quantity": random.randint(10,30)
                }
        print(f"[Fraud 1] {evil_factory} reusing serial number {self.reused_serial_number} for {core['quantity']} cartons of {core['medicine_name']}.")
        message = {**core, "sign": self.sign_data_for_entity(core,evil_factory)}
        try:
                            self.producer_medicine_stream.produce(
                                topic=self.medicine_producing_topic,
                                key=self.reused_serial_number,
                                value=json.dumps(message),
                                callback=delivery_report
                            )

                            self.producer_medicine_stream.flush()

        except:
            print("[Fraud 1] Aborted: Error generating the reuse_box_serial_fraud")
    
    # Fraud 2 : generating a box with unrealistic expiry date
    def generate_box_with_impossible_expiry_date(self):

        evil_factory=random.choice(list(self.factories.keys()))
        ssn=str(uuid.uuid4())
        core = {
                "medicine_name": random.choice(self.factories[evil_factory]),
                "factory": evil_factory,
                "serial_number": ssn,
                "production_date":self.clock.date_str() ,
                "expiry_date": (
                                self.clock.current_date
                                - timedelta(days=random.randint(EXPIRY_MIN_DAYS, EXPIRY_MAX_DAYS))
                        ).strftime("%Y-%m-%d"),
                "quantity": random.randint(10,30)
                }
        print(f"[Fraud 2] {evil_factory} producing {core['quantity']} cartons of {core['medicine_name']} with impossible expiry date {core['expiry_date']}.")
        message = {**core, "sign": self.sign_data_for_entity(core,evil_factory)}
        try:
                            self.producer_medicine_stream.produce(
                                topic=self.medicine_producing_topic,
                                key=ssn,
                                value=json.dumps(message),
                                callback=delivery_report
                            )

                            self.producer_medicine_stream.flush()

        except:
            print("[Fraud 2] Aborted: Error generating impossible expiry date fraud")

    
    # FRAUD 3 : impersonating a factory

    def cryptographic_impersonation(self):

        evil_factory=random.choice(list(self.factories.keys()))
        ssn=str(uuid.uuid4())
        core = {
                "medicine_name": random.choice(self.factories[evil_factory]),
                "factory": evil_factory,
                "serial_number": ssn,
                "production_date":self.clock.date_str() ,
                "expiry_date": (
                                self.clock.current_date
                                + timedelta(days=random.randint(EXPIRY_MIN_DAYS, EXPIRY_MAX_DAYS))
                        ).strftime("%Y-%m-%d"),
                "quantity": random.randint(10,30)
                }
        print(f"[Fraud 3] {evil_factory} impersonating factory to produce {core['quantity']} cartons of {core['medicine_name']} with an invalid signature.")
        message = {**core, "sign": self.sign_data_for_entity(core,evil_factory,use_custom=True)}
        try:
                            self.producer_medicine_stream.produce(
                                topic=self.medicine_producing_topic,
                                key=ssn,
                                value=json.dumps(message),
                                callback=delivery_report
                            )

                            self.producer_medicine_stream.flush()

        except:
            print("[Fraud 3] Aborted: Error generating cryptographic_impersonation")

    # Fraud 4 : transferring to non-existent entity
    def transfer_to_unregistered_entity(self):
        
        evil_factory=random.choice(list(self.factories.keys()))
        medicine=random.choice(self.factories[evil_factory])
        try:

            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

            stock_master_cartons_query = """
                     SELECT ssn,
                            expiry_date,
                            amount
                     FROM master_carton
                     WHERE assigned_to = %s
                       AND assigned_id = %s
                       AND name = %s
                     ORDER BY expiry_date ASC;
                 """

            cursor.execute(stock_master_cartons_query, ('FACTORY', evil_factory, medicine))
            master_cartons = cursor.fetchall()
                

            consumed_amount=int(0.15*len(master_cartons))
            quantity=consumed_amount 

            if quantity==0:
                 print(f"[Fraud 4] Aborted: {evil_factory} has no stock of {medicine} to transfer.")
                 return
            # update holder of master carton
            update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s,
                          assigned_id = %s
                      WHERE ssn = %s
                  """
                
            false_stock=str(uuid.uuid4())
            for master_carton in master_cartons:
                if consumed_amount <= 0:
                    break

                consumed_amount -= 1
                    # update in master_carton table
                cursor.execute(update_holder_query, ('STOCK', false_stock, master_carton['ssn']))

                self.get_db_connection().commit()

        except psycopg2.Error as err:
                print(f"Database Error: {err}")

        finally:
                if self.get_db_connection().closed == 0:
                    cursor.close()

        ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(consumed_amount)]
        
        print(f"[Fraud 4] {evil_factory} transferring {quantity} cartons of {medicine} to unregistered entity '{false_stock}'.")
        core = {
                "source_factory": evil_factory,
                "target_medicine": medicine,
                "quantity": quantity,
                'ssn_list': ssn_list,
                "target_stock": false_stock,
                "order_id": str(uuid.uuid4()),
                "date": self.clock.date_str(),
            }
        transfer_message = {**core, "sign": self.sign_data_for_entity(core, evil_factory)}

        try:
                self.producer_medicine_transferring.produce(
                    topic=self.medicine_transferring_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )

                self.producer_medicine_transferring.flush()
        except Exception as e:
            print(f"[Fraud 4] Aborted: Error generating Fraud 4: {e}")
            
    
    # Fraud 5: Reply to non-existent order
    def reply_to_ghost_order(self):
         
        cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
 
        evil_factory=random.choice(list(self.factories.keys()))
        medicine=random.choice(self.factories[evil_factory])
        
        getting_a_stock_query="""
        SELECT assigned_id
        FROM master_carton
        WHERE assigned_to= 'STOCK' 
        """

        cursor.execute(getting_a_stock_query)
        stocks=cursor.fetchall()
        if not stocks:
            print("[Fraud 5] Aborted: No stocks found in the database.")
            return
        false_stock=random.choice(stocks)['assigned_id']

        try:


            stock_master_cartons_query = """
                     SELECT ssn,
                            expiry_date,
                            amount
                     FROM master_carton
                     WHERE assigned_to = %s
                       AND assigned_id = %s
                       AND name = %s
                     ORDER BY expiry_date ASC;
                 """

            cursor.execute(stock_master_cartons_query, ('FACTORY', evil_factory, medicine))
            master_cartons = cursor.fetchall()
                

            consumed_amount=int(0.15*len(master_cartons))
            quantity=consumed_amount 

            if quantity==0:
                 print(f"[Fraud 5] Aborted: {evil_factory} has no stock of {medicine} to transfer.")
                 return
            # update holder of master carton
            update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s,
                          assigned_id = %s
                      WHERE ssn = %s
                  """                
            for master_carton in master_cartons:
                if consumed_amount <= 0:
                    break

                consumed_amount -= 1
                    # update in master_carton table
                cursor.execute(update_holder_query, ('STOCK', false_stock, master_carton['ssn']))

                self.get_db_connection().commit()

        except psycopg2.Error as err:
                print(f"Database Error: {err}")

        finally:
                if self.get_db_connection().closed == 0:
                    cursor.close()

        ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(consumed_amount)]
        
        print(f"[Fraud 5] {evil_factory} replying to a ghost order, sending {quantity} cartons of {medicine} to {false_stock}.")
        core = {
                "source_factory": evil_factory,
                "target_medicine": medicine,
                "quantity": quantity,
                'ssn_list': ssn_list,
                "target_stock": false_stock,
                "order_id": str(uuid.uuid4()),
                "date": self.clock.date_str(),
            }
        transfer_message = {**core, "sign": self.sign_data_for_entity(core, evil_factory)}

        try:
                self.producer_medicine_transferring.produce(
                    topic=self.medicine_transferring_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )

                self.producer_medicine_transferring.flush()
        except Exception as e:
            print(f"[Fraud 5] Aborted: Error generating Fraud 5: {e}")
         
        
        

    # Fraud 6: mismatch between written and actual transferred boxes

    def reply_with_a_mismatch(self):
         
        try:
            with self.consumer_lock:
                messages = self.consumer_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            print(f"[Fraud 6] Aborted: Fatal error consuming orders: {e}")
            return

        if not messages:
            print("[Fraud 6] Aborted: No orders to reply to.")
            return

        for msg in messages:
            if msg.error():
                print(f"[Factory] Consumer error: {msg.error()}")
                continue

            try:
                value = decode(msg)
                medicine = value["medicine_name"]
                quantity = int(value["quantity"])
                source_stock = value["stock"]
                order_id = value["order_id"]
                target_factory = value["factory"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                print(f"[Factory] Malformed order message — skipping: {e}")
                continue

            if target_factory not in self.factories:
                print(f"[Fraud 6] Skipped: Order {order_id}: unknown factory '{target_factory}'.")
                continue

            if medicine not in self.factories[target_factory]:
                print(f"[Fraud 6] Skipped: Order {order_id}: '{target_factory}' does not produce '{medicine}'.")
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                stock_master_cartons_query = """
                     SELECT ssn,
                            expiry_date,
                            amount
                     FROM master_carton
                     WHERE assigned_to = %s
                       AND assigned_id = %s
                       AND name = %s
                     ORDER BY expiry_date ASC;
                 """

                cursor.execute(stock_master_cartons_query, ('FACTORY', target_factory, medicine))
                master_cartons = cursor.fetchall()
                
                if len(master_cartons)< int(quantity):
                    print(f"[Fraud 6] Skipped: Insufficient stock for order {order_id}.")
                    continue

                # update holder of master carton
                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s,
                          assigned_id = %s
                      WHERE ssn = %s
                  """
                

                
                consumed_amount = int(quantity)
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break

                    consumed_amount -= 1
                    # update in master_carton table
                    cursor.execute(update_holder_query, ('STOCK', source_stock, master_carton['ssn']))

                self.get_db_connection().commit()

            except psycopg2.Error as err:
                print(f"Database Error: {err}")

            finally:
                if self.get_db_connection().closed == 0:
                    cursor.close()

            # transfer to stock
            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(quantity)]
            fake_qty = random.randint(10,100) # NOT SAME QUANTITY AS ORDER
            print(f"[Fraud 6] Replying to order {order_id} with a mismatched quantity: requested {quantity}, documented as {fake_qty}.")
            core = {
                "source_factory": target_factory,
                "target_medicine": medicine,
                "quantity": fake_qty,
                'ssn_list': ssn_list,
                "target_stock": source_stock,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_factory)}

            try:
                self.producer_medicine_transferring.produce(
                    topic=self.medicine_transferring_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )

                self.producer_medicine_transferring.flush()
            except Exception as e:
                print(f"[Fraud 6] Aborted: Error publishing transfer for order {order_id}: {e}")
        

    # Fraud 8: Reply with another medicine

    def reply_with_another_medicine(self):
        
        try:
            with self.consumer_lock:
                messages = self.consumer_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            print(f"[Fraud 8] Aborted: Fatal error consuming orders: {e}")
            return

        if not messages:
            print("[Fraud 8] Aborted: No orders to reply to.")
            return

        for msg in messages:
            if msg.error():
                print(f"[Factory] Consumer error: {msg.error()}")
                continue

            try:
                value = decode(msg)
                medicine = value["medicine_name"]
                quantity = int(value["quantity"])
                source_stock = value["stock"]
                order_id = value["order_id"]
                target_factory = value["factory"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                print(f"[Factory] Malformed order message — skipping: {e}")
                continue

            if target_factory not in self.factories:
                print(f"[Fraud 8] Skipped: Order {order_id}: unknown factory '{target_factory}'.")
                continue

            if medicine not in self.factories[target_factory]:
                print(f"[Fraud 8] Skipped: Order {order_id}: '{target_factory}' does not produce '{medicine}'.")
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
                
                # FRAUD INJECTION:
                original_med = medicine
                medicine=random.choice(self.factories[target_factory])
                print(f"[Fraud 8] Replying to order {order_id} with another medicine: requested {original_med}, actually sending {medicine}.")

                stock_master_cartons_query = """
                     SELECT ssn,
                            expiry_date,
                            amount
                     FROM master_carton
                     WHERE assigned_to = %s
                       AND assigned_id = %s
                       AND name = %s
                     ORDER BY expiry_date ASC;
                 """

                cursor.execute(stock_master_cartons_query, ('FACTORY', target_factory, medicine))
                master_cartons = cursor.fetchall()
                
                if len(master_cartons)< int(quantity):
                    print(f"[Fraud 8] Skipped: Insufficient stock for order {order_id}.")
                    continue

                # update holder of master carton
                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s,
                          assigned_id = %s
                      WHERE ssn = %s
                  """
                

                
                consumed_amount = int(quantity)
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break

                    consumed_amount -= 1
                    # update in master_carton table
                    cursor.execute(update_holder_query, ('STOCK', source_stock, master_carton['ssn']))

                self.get_db_connection().commit()

            except psycopg2.Error as err:
                print(f"Database Error: {err}")

            finally:
                if self.get_db_connection().closed == 0:
                    cursor.close()

            # transfer to stock
            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(quantity)]
            core = {
                "source_factory": target_factory,
                "target_medicine": medicine,
                "quantity": quantity,
                'ssn_list': ssn_list,
                "target_stock": source_stock,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_factory)}

            try:
                self.producer_medicine_transferring.produce(
                    topic=self.medicine_transferring_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )

                self.producer_medicine_transferring.flush()
            except Exception as e:
                print(f"[Fraud 8] Aborted: Error publishing transfer for order {order_id}: {e}")
        


    # Fraud 9: transfer more than needed

    def reply_with_more_than_needed(self):
        
        try:
            with self.consumer_lock:
                messages = self.consumer_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            print(f"[Fraud 9] Aborted: Fatal error consuming orders: {e}")
            return

        if not messages:
            print("[Fraud 9] Aborted: No orders to reply to.")
            return

        for msg in messages:
            if msg.error():
                print(f"[Factory] Consumer error: {msg.error()}")
                continue

            try:
                value = decode(msg)
                medicine = value["medicine_name"]
                quantity = int(value["quantity"])
                source_stock = value["stock"]
                order_id = value["order_id"]
                target_factory = value["factory"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                print(f"[Factory] Malformed order message — skipping: {e}")
                continue

            if target_factory not in self.factories:
                print(f"[Fraud 9] Skipped: Order {order_id}: unknown factory '{target_factory}'.")
                continue

            if medicine not in self.factories[target_factory]:
                print(f"[Fraud 9] Skipped: Order {order_id}: '{target_factory}' does not produce '{medicine}'.")
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                stock_master_cartons_query = """
                     SELECT ssn,
                            expiry_date,
                            amount
                     FROM master_carton
                     WHERE assigned_to = %s
                       AND assigned_id = %s
                       AND name = %s
                     ORDER BY expiry_date ASC;
                 """

                cursor.execute(stock_master_cartons_query, ('FACTORY', target_factory, medicine))
                master_cartons = cursor.fetchall()
                
                delta=random.randint(1,5)
                if len(master_cartons)< int(quantity)+delta:
                    print(f"[Fraud 9] Skipped: Insufficient stock to send extra for order {order_id}.")
                    continue

                # update holder of master carton
                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s,
                          assigned_id = %s
                      WHERE ssn = %s
                  """
                

                
                consumed_amount = int(quantity)+delta
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break

                    consumed_amount -= 1
                    # update in master_carton table
                    cursor.execute(update_holder_query, ('STOCK', source_stock, master_carton['ssn']))

                self.get_db_connection().commit()

            except psycopg2.Error as err:
                print(f"Database Error: {err}")

            finally:
                if self.get_db_connection().closed == 0:
                    cursor.close()

            # transfer to stock
            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(quantity)+delta]
            print(f"[Fraud 9] Replying to order {order_id} with more than needed: requested {quantity}, sending {quantity + delta}.")
            core = {
                "source_factory": target_factory,
                "target_medicine": medicine,
                "quantity": quantity+delta,
                'ssn_list': ssn_list,
                "target_stock": source_stock,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_factory)}

            try:
                self.producer_medicine_transferring.produce(
                    topic=self.medicine_transferring_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )

                self.producer_medicine_transferring.flush()
            except Exception as e:
                print(f"[Fraud 9] Aborted: Error publishing transfer for order {order_id}: {e}")
        


    # Fraud 10: shipping more than owned
    def reply_with_more_than_owned(self):
         
        try:
            with self.consumer_lock:
                messages = self.consumer_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            print(f"[Fraud 10] Aborted: Fatal error consuming orders: {e}")
            return

        if not messages:
            print("[Fraud 10] Aborted: No orders to reply to.")
            return

        for msg in messages:
            if msg.error():
                print(f"[Factory] Consumer error: {msg.error()}")
                continue

            try:
                value = decode(msg)
                medicine = value["medicine_name"]
                quantity = int(value["quantity"])
                source_stock = value["stock"]
                order_id = value["order_id"]
                target_factory = value["factory"]
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                print(f"[Factory] Malformed order message — skipping: {e}")
                continue

            if target_factory not in self.factories:
                print(f"[Fraud 10] Skipped: Order {order_id}: unknown factory '{target_factory}'.")
                continue

            if medicine not in self.factories[target_factory]:
                print(f"[Fraud 10] Skipped: Order {order_id}: '{target_factory}' does not produce '{medicine}'.")
                continue

            cursor = None
            try:
                cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                stock_master_cartons_query = """
                     SELECT ssn,
                            expiry_date,
                            amount
                     FROM master_carton
                     WHERE assigned_to = %s
                       AND assigned_id = %s
                       AND name = %s
                     ORDER BY expiry_date ASC;
                 """

                cursor.execute(stock_master_cartons_query, ('FACTORY', target_factory, medicine))
                master_cartons = cursor.fetchall()
                
                if len(master_cartons)> int(quantity):
                    print(f"[Fraud 10] Skipped: Already own enough stock for order {order_id}, cannot fake inventory.")
                    continue

                # update holder of master carton
                update_holder_query = """
                      UPDATE master_carton
                      SET assigned_to = %s,
                          assigned_id = %s
                      WHERE ssn = %s
                  """
                

                
                consumed_amount = len(master_cartons)
                for master_carton in master_cartons:
                    if consumed_amount <= 0:
                        break

                    consumed_amount -= 1
                    # update in master_carton table
                    cursor.execute(update_holder_query, ('STOCK', source_stock, master_carton['ssn']))

                self.get_db_connection().commit()

            except psycopg2.Error as err:
                print(f"Database Error: {err}")

            finally:
                if self.get_db_connection().closed == 0:
                    cursor.close()

            # transfer to stock
            ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:len(master_cartons)]

            print(f"[Fraud 10] Replying to order {order_id} with more than owned: requested {quantity}, actually own {len(master_cartons)}, faking {int(quantity) - len(master_cartons)} cartons.")
            # Made up Inventory
            for x in range(int(quantity)-len(master_cartons)):
                ssn_list.append(str(uuid.uuid4()))    


            core = {
                "source_factory": target_factory,
                "target_medicine": medicine,
                "quantity": quantity,
                'ssn_list': ssn_list,
                "target_stock": source_stock,
                "order_id": order_id,
                "date": self.clock.date_str(),
            }
            transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_factory)}

            try:
                self.producer_medicine_transferring.produce(
                    topic=self.medicine_transferring_topic,
                    key=str(uuid.uuid4()),
                    value=json.dumps(transfer_message),
                    callback=delivery_report
                )

                self.producer_medicine_transferring.flush()
            except Exception as e:
                print(f"[Fraud 10] Aborted: Error publishing transfer for order {order_id}: {e}")
        


    # Fraud 11: Reply more than once to same order
    def repeat_shippment(self):
        try:
            with self.consumer_lock:
                messages = self.consumer_orders.consume(num_messages=1, timeout=0.05)
        except Exception as e:
            print(f"[Fraud 11] Aborted: Fatal error consuming orders: {e}")
            return

        if not messages:
            print("[Fraud 11] Aborted: No orders to reply to.")
            return

        for msg in messages:
            for i in range(2):
                if msg.error():
                    print(f"[Factory] Consumer error: {msg.error()}")
                    continue

                try:
                    value = decode(msg)
                    medicine = value["medicine_name"]
                    quantity = int(value["quantity"])
                    source_stock = value["stock"]
                    order_id = value["order_id"]
                    target_factory = value["factory"]
                    print(f"[Fraud 11] Repeat shipment pass {i+1}/2 for order {order_id}.")
                except (KeyError, ValueError, json.JSONDecodeError) as e:
                    print(f"[Factory] Malformed order message — skipping: {e}")
                    continue

                if target_factory not in self.factories:
                    print(f"[Fraud 11] Skipped: Order {order_id}: unknown factory '{target_factory}'.")
                    continue

                if medicine not in self.factories[target_factory]:
                    print(f"[Fraud 11] Skipped: Order {order_id}: '{target_factory}' does not produce '{medicine}'.")
                    continue

                cursor = None
                try:
                    cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

                    stock_master_cartons_query = """
                        SELECT ssn,
                                expiry_date,
                                amount
                        FROM master_carton
                        WHERE assigned_to = %s
                        AND assigned_id = %s
                        AND name = %s
                        ORDER BY expiry_date ASC;
                    """

                    cursor.execute(stock_master_cartons_query, ('FACTORY', target_factory, medicine))
                    master_cartons = cursor.fetchall()
                    
                    if len(master_cartons)< int(quantity):
                        print(f"[Fraud 11] Skipped: Insufficient stock for order {order_id}.")
                        continue

                    # update holder of master carton
                    update_holder_query = """
                        UPDATE master_carton
                        SET assigned_to = %s,
                            assigned_id = %s
                        WHERE ssn = %s
                    """
                    

                    
                    consumed_amount = int(quantity)
                    for master_carton in master_cartons:
                        if consumed_amount <= 0:
                            break

                        consumed_amount -= 1
                        # update in master_carton table
                        cursor.execute(update_holder_query, ('STOCK', source_stock, master_carton['ssn']))

                    self.get_db_connection().commit()

                except psycopg2.Error as err:
                    print(f"Database Error: {err}")

                finally:
                    if self.get_db_connection().closed == 0:
                        cursor.close()

                # transfer to stock
                ssn_list = [master_carton['ssn'] for master_carton in master_cartons][:int(quantity)]
                core = {
                    "source_factory": target_factory,
                    "target_medicine": medicine,
                    "quantity": quantity,
                    'ssn_list': ssn_list,
                    "target_stock": source_stock,
                    "order_id": order_id,
                    "date": self.clock.date_str(),
                }
                transfer_message = {**core, "sign": self.sign_data_for_entity(core, target_factory)}

                try:
                    self.producer_medicine_transferring.produce(
                        topic=self.medicine_transferring_topic,
                        key=str(uuid.uuid4()),
                        value=json.dumps(transfer_message),
                        callback=delivery_report
                    )

                    self.producer_medicine_transferring.flush()
                except Exception as e:
                    print(f"[Fraud 11] Aborted: Error publishing transfer for order {order_id}: {e}")
        
        
    def inject_poisson_fraud(self, lambda_rate=0.5):
        # Determine the number of fraud events this tick based on Poisson distribution
        num_frauds_this_tick = np.random.poisson(lambda_rate)
        
        if num_frauds_this_tick == 0:
            return

        # Map all fraud methods into a list
        available_frauds = [
            self.reuse_box_serial,
            self.generate_box_with_impossible_expiry_date,
            self.cryptographic_impersonation,
            self.transfer_to_unregistered_entity,
            self.reply_to_ghost_order,
            self.reply_with_a_mismatch,
            self.reply_with_another_medicine,
            self.reply_with_more_than_needed,
            self.reply_with_more_than_owned,
            self.repeat_shippment
        ]

        # Trigger exactly one random fraud for each Poisson event generated
        for _ in range(num_frauds_this_tick):
            chosen_fraud = random.choice(available_frauds)
            
            try:
                print(f"[Fraud Alert] Triggering: {chosen_fraud.__name__}")
                chosen_fraud()
            except Exception as e:
                print(f"[Fraud Failure] {chosen_fraud.__name__} failed: {e}")      
  

if __name__ == "__main__":

    factory = Factory()

    with open('factory_keys.json') as json_file:
        my_keys = json.load(json_file)


    print("START FACTORIES SETUP")
    # call only once
    factory.setup_factories(factories_path="new_factories.json",medicine_path="medicine.json",first_time=True,initial_keys=my_keys)


    factory.consumer_orders.subscribe([factory.orders_listening_topic])


    import threading
    
    MEDICINE_GENERATION_RATE = 1.0
    ORDER_LISTENING_RATE = 1.0
    FRAUD_INJECTION_RATE = 1.0

    def generation_thread():
        while True:
            try:
                factory.stream_medicine_generation()
                factory.tick()
                time.sleep(MEDICINE_GENERATION_RATE)
            except Exception as e:
                print(f"Error in generation thread: {e}")

    def order_thread():
        while True:
            try:
                factory.listen_for_orders()
                factory.tick()
                time.sleep(ORDER_LISTENING_RATE)
            except Exception as e:
                print(f"Error in order thread: {e}")

    def fraud_thread():
        while True:
            try:
                factory.inject_poisson_fraud(lambda_rate=1.0)
                time.sleep(FRAUD_INJECTION_RATE * 10) # fraud is less frequent
            except Exception as e:
                print(f"Error in fraud thread: {e}")

    t1 = threading.Thread(target=generation_thread, daemon=True)
    t2 = threading.Thread(target=order_thread, daemon=True)
    t3 = threading.Thread(target=fraud_thread, daemon=True)

    t1.start()
    t2.start()
    t3.start()

    while True:
        time.sleep(10)