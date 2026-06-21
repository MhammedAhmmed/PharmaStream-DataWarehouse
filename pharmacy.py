import json
import threading
import time
import uuid
from datetime import datetime, timedelta
import random
from inspect import unwrap
import numpy as np

import psycopg2
import psycopg2.extras

from utils import *
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from confluent_kafka import Producer, Consumer
from config import *
from sim_clock import SimClock

# TODO: update rate of consumption
# TODO: change poll() with conume()

class Pharmacy:
    def __init__(self, producer_config=None, consumer_config=None,
                mysql_config=None, pharmacies=None, patients=None, medicines=None, medicine_keys=None, seconds_per_day=50.0):
        # Only initialize the Producer if config is provided
        self.pharmacy_producer = Producer(producer_config) if producer_config else None
        # Only initialize the Consumer if config is provided
        self.pharmacy_consumer = Consumer(consumer_config) if consumer_config else None
        self.thread_local = threading.local()
        self.consumer_lock = threading.Lock()

    
        self.pharmacies = pharmacies
        self.patients = patients
        self.medicines = medicines
        self.medicine_keys = medicine_keys
        self.clock = SimClock(datetime(2026,5,29), seconds_per_day=seconds_per_day)
        
        self.false_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        ).private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')

    
    def get_db_connection(self):
        if not hasattr(self.thread_local, 'db_conn') or self.thread_local.db_conn.closed != 0:
            self.thread_local.db_conn = postgres_config()
        return self.thread_local.db_conn

    def tick(self):
        if self.clock.maybe_advance():
            print(f"[Pharmacy] Simulation date → {self.clock.date_str()}")


    def setup_pharmacies(self):
        print(f"Successfully initialized {len(self.pharmacies)} pharmacies with 0 cartons.")
        print("[Pharmacy Init] Generating initial 1 box orders for a random sample of medicines per pharmacy...")

        cursor = None
        try:
            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            inserted_count = 0

            # Get a list of all stocks that have received at least one carton.
            all_stocks_query = "SELECT DISTINCT assigned_id FROM master_carton WHERE assigned_to = 'STOCK'"
            cursor.execute(all_stocks_query)
            all_stocks = [s['assigned_id'] for s in cursor.fetchall()]

            if not all_stocks:
                print("[Pharmacy Init] Warning: No stocks found with inventory. Cannot generate initial orders.")
                return

            for pharmacy in self.pharmacies:
                # Choose a random sample of medicines (e.g., 3 to 7)
                num_meds = min(random.randint(3, 7), len(self.medicine_keys))
                selected_medicines = random.sample(self.medicine_keys, num_meds)

                for med_name in selected_medicines:
                    qty = 1
                    selected_stock = random.choice(all_stocks)

                    order = {
                        "pharmacy": str(pharmacy['name']) + "_" + str(pharmacy['id']),
                        "nonce": str(uuid.uuid4()),
                        "stock": selected_stock,
                        "medicine_name": med_name,
                        "quantity": qty,
                        "order_date": str(self.clock.current_date),
                        "order_id": str(uuid.uuid4()),
                    }

                    order_encoding = encode(order)
                    order['sign'] = sign(pharmacy['private_key'], order_encoding)

                    if self.pharmacy_producer:
                        self.pharmacy_producer.produce(
                            topic=pharmacy_orders_topic(),
                            key=str(uuid.uuid4()),
                            value=encode(order),
                            callback=delivery_report
                        )
                        inserted_count += 1
                        
                        if inserted_count % 1000 == 0:
                            self.pharmacy_producer.poll(0)

            if self.pharmacy_producer:
                self.pharmacy_producer.flush()
            print(f"[Pharmacy Init] Successfully generated {inserted_count} initial orders.")

        except psycopg2.Error as err:
            print(f"Database Error during setup_pharmacies: {err}")
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()


    def subscribe(self, topics):
        if self.pharmacy_consumer:
            self.pharmacy_consumer.subscribe(topics)
        else:
            print("⚠️ Warning: Attempted to subscribe, but no consumer is initialized.")

    def consume(self):
        if not self.pharmacy_consumer:
            return None

        with self.consumer_lock:
            msg = self.pharmacy_consumer.poll(timeout=1.0)

        if msg is None:
            print("No message received within timeout")
            return None

        if msg.error():
            print(f"Error: {msg.error()}")
            return None

        consumed_prescription = decode(msg)
        #print(f"Received: {consumed_prescription}")

        return consumed_prescription

    def try_dispense_prescription(self, prescription):
        self.get_db_connection().commit()
        cursor = None
        try:
            medicine_name = prescription["drug_info"]["name"]
            required_frequency = int(prescription['drug_info']['frequency'])

            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

            valid_pharmacies_query = """ 
                SELECT
                    assigned_id,
                    SUM(amount) as total_amount
                FROM
                    master_carton
                WHERE
                    assigned_to = %s AND
                    name = %s
                GROUP BY
                    assigned_id
                HAVING
                    SUM(amount) >= %s;
            """

            cursor.execute(valid_pharmacies_query, ('PHARMACY', medicine_name, required_frequency))
            valid_pharmacies = cursor.fetchall()

            if not valid_pharmacies:
                return False, None

            selected_pharmacy_record = random.choice(valid_pharmacies)
            selected_pharmacy_id = selected_pharmacy_record['assigned_id']

            selected_pharmacy = next((p for p in self.pharmacies if str(p["id"]) == str(selected_pharmacy_id)), None)

            if selected_pharmacy:
                return True, selected_pharmacy
            else:
                return False, None

        except psycopg2.Error as err:
            print(f"Database Error: {err}")
            return False, None
        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()

    def dispense_prescription(self, prescription, pharmacy):
        self.get_db_connection().commit()
        cursor = None
        try:
            pharmacy_id = str(pharmacy["id"])
            medicine_name = prescription["drug_info"]["name"]
            required_frequency = prescription['drug_info']['frequency']


            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

            # get pharmacy master cartons
            pharmacy_master_cartons_query = """
                 SELECT ssn,
                        amount
                 FROM master_carton
                 WHERE 
                     assigned_to = %s AND 
                     assigned_id = %s AND 
                     name = %s
                     AND amount > 0
                 ORDER BY expiry_date ASC;
            """

            cursor.execute(pharmacy_master_cartons_query, ('PHARMACY', pharmacy_id, medicine_name))
            pharmacy_master_cartons = cursor.fetchall()

            # dispense the prescription
            produced_prescription = {
                'pharmacy_id': pharmacy_id,
                'pharmacy_name': str(pharmacy["name"]),
                'prescription_id': prescription["prescription_id"],
                'patient_ssn': prescription["patient_info"]["ssn"],
                'medicine': medicine_name,
                'frequency': required_frequency,
                'ssn_list': []
            }

            # update pharmacy stock
            updated_pharmacy_master_cartons_query = """
                UPDATE master_carton
                SET amount = %s
                WHERE ssn = %s
            """
            consumed_amount = int(required_frequency)
            for master_carton in pharmacy_master_cartons:
                if consumed_amount <= 0:
                    break

                take = min(master_carton['amount'], consumed_amount)
                master_carton['amount'] -= take
                consumed_amount -= take

                # add master_cartons dispensed and its amount into the dispensed prescription
                updated_dispensed_master_carton = {
                    'ssn': master_carton['ssn'],
                    'quantity': take
                }
                produced_prescription['ssn_list'].append(updated_dispensed_master_carton)

                # update in master_carton table
                cursor.execute(updated_pharmacy_master_cartons_query, (master_carton['amount'], master_carton['ssn']))

            self.get_db_connection().commit()

            # add the other two fields
            produced_prescription['prescription_status'] = 'DISPENSED'
            produced_prescription['signed_date'] = str(self.clock.current_date)

            # sign on message
            produced_prescription_encoding = encode(produced_prescription)
            sig = sign(pharmacy['private_key'], produced_prescription_encoding)
            produced_prescription['sign'] = sig

            # encode the signed prescription
            signed_produced_prescription_encoding = encode(produced_prescription)

            return signed_produced_prescription_encoding

        except psycopg2.Error as err:
            print(f"Database Error: {err}")

        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()

    def make_order(self):
        self.get_db_connection().commit()
        cursor = None
        try:
            # select random pharmacy to make order
            selected_pharmacy = random.choice(self.pharmacies)
            pharmacy_assigned_id = str(selected_pharmacy['id'])

            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)

            # Find a medicine this pharmacy has 0 stock of
            cursor.execute("""
                SELECT name, SUM(amount) as total
                FROM master_carton
                WHERE assigned_to = 'PHARMACY' AND assigned_id = %s
                GROUP BY name
            """, (pharmacy_assigned_id,))
            
            pharmacy_inventory = {row['name']: row['total'] for row in cursor.fetchall()}
            needed_medicines = [m for m in self.medicine_keys if pharmacy_inventory.get(m, 0) == 0]
            
            if not needed_medicines:
                return None

            # select random needed medicine
            selected_medicine = random.choice(needed_medicines)
            selected_quantity = 1

            # get all valid stocks that have this medicine
            valid_stocks_query = """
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

            cursor.execute(valid_stocks_query, ('STOCK', selected_medicine, selected_quantity))
            valid_stocks = cursor.fetchall()

            if not valid_stocks:
                return None

            # select random stock to order from
            selected_stock = random.choice(valid_stocks)

            # TODO: check for the stock and pharmacy field
            order = {
              "pharmacy": str(selected_pharmacy['name']) + "_" + str(selected_pharmacy['id']),
              "nonce": str(uuid.uuid4()),
              "stock": selected_stock['assigned_id'],
              "medicine_name": selected_medicine,
              "quantity": selected_quantity,
              "order_date": str(self.clock.current_date),
              "order_id": str(uuid.uuid4()),
            }

            # sign on message
            order_encoding = encode(order)
            sig = sign(selected_pharmacy['private_key'], order_encoding)
            order['sign'] = sig

            # encode the signed order
            signed_order_encoding = encode(order)

            return signed_order_encoding

        except psycopg2.Error as err:
            print(f"Database Error: {err}")

        finally:
            if self.get_db_connection().closed == 0 and cursor:
                cursor.close()


    def produce(self, topic, value):
        self.pharmacy_producer.produce(
            topic=topic,
            value=value,
            callback=delivery_report
        )

        self.pharmacy_producer.flush()

    def run_stock_pharmacy_transfer_service(self, consume_topic):
        self.subscribe(consume_topic)
        print(f"🚀 Stock Transfer Service started on: {consume_topic[0]}")

        while True:
            try:
                self.tick()
                self.consume()
            except Exception as e:
                print(f"Error in Stock-Pharmacy transfer: {e}")

    def run_ordering_service(self, topic):
        print(f"🚀 Ordering Service started on topic: {topic}")
        while True:
            try:
                self.tick()
                order_encoding = self.make_order()
                self.produce(topic, order_encoding)
                time.sleep(random.randint(5, 10))
            except Exception as e:
                print(f"Error in Ordering Service: {e}")

    def run_prescription_service(self, produce_topic, consume_topic):
        self.subscribe([consume_topic])
        print(f"🚀 Prescription Service started on: {consume_topic}")

        while True:
            try:
                self.tick()
                # consume prescription
                prescription = self.consume()
                if not prescription:
                    continue

                # time delay
                time.sleep(1)

                # try dispensing prescription
                success, pharmacy = self.try_dispense_prescription(prescription)

                if success:
                    dispensed_prescription = self.dispense_prescription(prescription, pharmacy)

                    # produce dispensed prescription
                    self.produce(produce_topic, dispensed_prescription)

                    print(f"✅ Dispensed: {prescription['prescription_id']}")
                else:
                    # retry dispensing it
                    self.produce(consume_topic, encode(prescription))
                    print(f"❌ Out of Stock. Re-queued: {prescription['prescription_id']}")

                # time delay
                time.sleep(1)

            except Exception as e:
                print(f"Error in Prescription Service: {e}")

    # --- PHARMACY FRAUD GENERATION ---

    # Fraud 1: Selling medicine other than what is in prescription
    def fraud_dispense_wrong_medicine(self):
        prescription = self.consume()
        if not prescription or "drug_info" not in prescription:
            return
            
        original_medicine = prescription['drug_info']['name']
        # Swap the medicine to something else
        wrong_medicine = random.choice([m for m in self.medicine_keys if m != original_medicine])
        prescription['drug_info']['name'] = wrong_medicine
        
        success, pharmacy = self.try_dispense_prescription(prescription)
        if success:
            print(f"[Fraud 1] Dispensing wrong medicine: {wrong_medicine} instead of {original_medicine} for prescription {prescription['prescription_id']}")
            dispensed = self.dispense_prescription(prescription, pharmacy)
            self.produce(prescription_dispensing_topic(), dispensed)
        else:
            # If we couldn't fulfill the fraudulent swap, put it back as original
            prescription['drug_info']['name'] = original_medicine
            self.produce(prescription_generation_topic(), encode(prescription))


    # Fraud 2: Selling medicine to fake prescription
    def fraud_fake_prescription(self):
        fake_medicine = random.choice(self.medicine_keys)
        fake_patient = random.choice(self.patients)
        fake_prescription = {
            'prescription_id': str(uuid.uuid4().int),
            'drug_info': {
                'name': fake_medicine,
                'frequency': random.randint(1, 3)
            },
            'patient_info': {
                'ssn': str(fake_patient['ssn']), 
                'name': str(fake_patient['name'])
            }
        }
        
        success, pharmacy = self.try_dispense_prescription(fake_prescription)
        if success:
            print(f"[Fraud 2] Selling to a locally-generated fake prescription: {fake_prescription['prescription_id']}")
            dispensed = self.dispense_prescription(fake_prescription, pharmacy)
            self.produce(prescription_dispensing_topic(), dispensed)

    # Fraud 3: Double dipping (Re-dispense for same prescription)
    def fraud_double_dipping(self):
        prescription = self.consume()
        if not prescription or "drug_info" not in prescription:
            return
            
        success, pharmacy = self.try_dispense_prescription(prescription)
        if success:
            print(f"[Fraud 3] Double dipping! Legitimate first dispense for {prescription['prescription_id']}")
            dispensed1 = self.dispense_prescription(prescription, pharmacy)
            self.produce(prescription_dispensing_topic(), dispensed1)
            
            # Immediately try to dispense the exact same prescription again
            success2, pharmacy2 = self.try_dispense_prescription(prescription)
            if success2:
                print(f"[Fraud 3] Double dipping! Second fraudulent dispense for {prescription['prescription_id']}")
                dispensed2 = self.dispense_prescription(prescription, pharmacy2)
                self.produce(prescription_dispensing_topic(), dispensed2)
        else:
            self.produce(prescription_generation_topic(), encode(prescription))

    # Fraud 4: Ordering big amount (15-50 boxes)
    def fraud_order_large_amount(self):
        self.get_db_connection().commit()
        cursor = None
        try:
            selected_pharmacy = random.choice(self.pharmacies)
            selected_medicine = random.choice(self.medicine_keys)
            large_qty = random.randint(15, 50)
            
            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cursor.execute("SELECT DISTINCT assigned_id FROM master_carton WHERE assigned_to = 'STOCK' AND name = %s LIMIT 10", (selected_medicine,))
            stocks = cursor.fetchall()
            if not stocks:
                return
            selected_stock = random.choice(stocks)['assigned_id']

            print(f"[Fraud 4] {selected_pharmacy['name']} ordering huge amount: {large_qty} cartons of {selected_medicine}")
            order = {
              "pharmacy": str(selected_pharmacy['name']) + "_" + str(selected_pharmacy['id']),
              "nonce": str(uuid.uuid4()),
              "stock": selected_stock,
              "medicine_name": selected_medicine,
              "quantity": large_qty,
              "order_date": str(self.clock.current_date),
              "order_id": str(uuid.uuid4()),
            }
            
            order_encoding = encode(order)
            order['sign'] = sign(selected_pharmacy['private_key'], order_encoding)
            self.produce(pharmacy_orders_topic(), encode(order))
        except Exception as e:
            print(f"[Fraud 4 Error] {e}")
        finally:
            if cursor and self.get_db_connection().closed == 0:
                cursor.close()

    # Fraud 5: Ordering small amounts fast (Smurfing)
    def fraud_order_smurfing(self):
        self.get_db_connection().commit()
        cursor = None
        try:
            selected_pharmacy = random.choice(self.pharmacies)
            selected_medicine = random.choice(self.medicine_keys)
            
            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cursor.execute("SELECT DISTINCT assigned_id FROM master_carton WHERE assigned_to = 'STOCK' AND name = %s LIMIT 10", (selected_medicine,))
            stocks = cursor.fetchall()
            if not stocks:
                return
            selected_stock = random.choice(stocks)['assigned_id']

            num_orders = random.randint(10, 15)
            print(f"[Fraud 5] {selected_pharmacy['name']} smurfing {num_orders} micro-orders for {selected_medicine}")
            
            for _ in range(num_orders):
                small_qty = random.randint(1, 2)
                order = {
                  "pharmacy": str(selected_pharmacy['name']) + "_" + str(selected_pharmacy['id']),
                  "nonce": str(uuid.uuid4()),
                  "stock": selected_stock,
                  "medicine_name": selected_medicine,
                  "quantity": small_qty,
                  "order_date": str(self.clock.current_date),
                  "order_id": str(uuid.uuid4()),
                }
                
                order_encoding = encode(order)
                order['sign'] = sign(selected_pharmacy['private_key'], order_encoding)
                self.produce(pharmacy_orders_topic(), encode(order))
        except Exception as e:
            print(f"[Fraud 5 Error] {e}")
        finally:
            if cursor and self.get_db_connection().closed == 0:
                cursor.close()

    # Fraud 6: Crypto issue in ordering (Impersonation)
    def fraud_impersonation(self):
        self.get_db_connection().commit()
        cursor = None
        try:
            selected_pharmacy = random.choice(self.pharmacies)
            selected_medicine = random.choice(self.medicine_keys)
            qty = random.randint(1, 3)
            
            cursor = self.get_db_connection().cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cursor.execute("SELECT DISTINCT assigned_id FROM master_carton WHERE assigned_to = 'STOCK' AND name = %s LIMIT 10", (selected_medicine,))
            stocks = cursor.fetchall()
            if not stocks:
                return
            selected_stock = random.choice(stocks)['assigned_id']

            print(f"[Fraud 6] Impersonating pharmacy {selected_pharmacy['name']} to order {qty} of {selected_medicine} with false RSA key")
            order = {
              "pharmacy": str(selected_pharmacy['name']) + "_" + str(selected_pharmacy['id']),
              "nonce": str(uuid.uuid4()),
              "stock": selected_stock,
              "medicine_name": selected_medicine,
              "quantity": qty,
              "order_date": str(self.clock.current_date),
              "order_id": str(uuid.uuid4()),
            }
            
            order_encoding = encode(order)
            order['sign'] = sign(self.false_key, order_encoding)
            self.produce(pharmacy_orders_topic(), encode(order))
        except Exception as e:
            print(f"[Fraud 6 Error] {e}")
        finally:
            if cursor and self.get_db_connection().closed == 0:
                cursor.close()

    def inject_poisson_fraud(self, lambda_rate=0.5):
        self.get_db_connection().commit()
        
        num_frauds_this_tick = np.random.poisson(lambda_rate)
        if num_frauds_this_tick == 0:
            return
            
        available_frauds = [
            self.fraud_dispense_wrong_medicine,
            self.fraud_fake_prescription,
            self.fraud_double_dipping,
            self.fraud_order_large_amount,
            self.fraud_order_smurfing,
            self.fraud_impersonation
        ]
        
        for _ in range(num_frauds_this_tick):
            chosen_fraud = random.choice(available_frauds)
            try:
                print(f"[Fraud Alert] Triggering: {chosen_fraud.__name__}")
                chosen_fraud()
            except Exception as e:
                print(f"[Fraud Failure] {chosen_fraud.__name__} failed: {e}")

if __name__ == "__main__":
    # load physicians
    pharmacies = read_csv_file('../setup_files/pharmacies.csv')[:100]

    # load patients
    patients = read_csv_file('../setup_files/patients.csv')[:100000]

    # load medicines
    medicines = read_json_file('../medicine.json')
    medicine_keys = list(medicines.keys())

    # initialize pharmacy
    pharmacy_service = Pharmacy(
        pharmaceutical_producer_config(),
        pharmaceutical_consumer_config(),
        postgres_config(),
        pharmacies,
        patients,
        medicines,
        medicine_keys
    )

    # setup pharmacies stock (call only once)
    pharmacy_service.setup_pharmacies()

    pharmacy_service.subscribe([
        prescription_generation_topic()
    ])

    print("🚀 Pharmacy Service started (Alternating Ordering and Dispensing)...")
    # time.sleep(600)
    import threading

    ORDERING_RATE = 0.1
    DISPENSING_RATE = 0.1
    FRAUD_INJECTION_RATE = 0.1

    def ordering_thread():
        while True:
            try:
                pharmacy_service.tick()
                order_encoding = pharmacy_service.make_order()
                if order_encoding:
                    pharmacy_service.produce(pharmacy_orders_topic(), order_encoding)
                time.sleep(ORDERING_RATE)
            except Exception as e:
                print(f"Error in Ordering Phase: {e}")

    def dispensing_thread():
        while True:
            try:
                pharmacy_service.tick()
                prescription = pharmacy_service.consume()
                if prescription and "drug_info" in prescription:
                    success, pharmacy = pharmacy_service.try_dispense_prescription(prescription)

                    if success:
                        dispensed_prescription = pharmacy_service.dispense_prescription(prescription, pharmacy)
                        pharmacy_service.produce(prescription_dispensing_topic(), dispensed_prescription)
                        print(f"✅ Dispensed: {prescription['prescription_id']}")
                    else:
                        pharmacy_service.produce(prescription_generation_topic(), encode(prescription))
                        print(f"❌ Out of Stock. Re-queued: {prescription['prescription_id']}")
                time.sleep(DISPENSING_RATE)
            except Exception as e:
                print(f"Error in Dispensing Phase: {e}")

    def fraud_thread():
        while True:
            try:
                pharmacy_service.inject_poisson_fraud(lambda_rate=0.05)
                time.sleep(FRAUD_INJECTION_RATE)
            except Exception as e:
                print(f"Error in Fraud Injection: {e}")

    t1 = threading.Thread(target=ordering_thread, daemon=True)
    t2 = threading.Thread(target=dispensing_thread, daemon=True)
    t3 = threading.Thread(target=fraud_thread, daemon=True)

    t1.start()
    t2.start()
    t3.start()

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("\n🛑 Stopping all pharmacy services...")
    finally:
        if pharmacy_service.pharmacy_consumer:
            pharmacy_service.pharmacy_consumer.close()
        print("Done.")