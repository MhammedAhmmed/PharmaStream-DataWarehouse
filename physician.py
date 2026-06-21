import random
import time
import uuid
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import numpy as np
from utils import *
from config import *
from datetime import datetime, timedelta
from confluent_kafka import Producer
from sim_clock import SimClock

# TODO: instead of selecting based on governate, select random patient
#  -> select random physician based on patient governate
#  -> select random pharmacy based on patient governate
# TODO: update creation_date, expiry_date
# TODO: update rate of production
# TODO: may update prescriptions written based on region also
# TODO: instead of randomly chose medicine, chose based on patient disease
# TODO: change prescription status into
#  ENUM {'NOT-DISPENSED', 'PARTIALLY-DISPENSED', 'DISPENSED'}

class Physician:
    def __init__(self, config, physicians, patients, medicines, medicine_keys, governate_names,
        governate_probabilities, seconds_per_day=50.0):
        self.physicians = physicians
        self.patients = patients
        self.medicines = medicines
        self.medicine_keys = medicine_keys
        self.governate_names = governate_names
        self.governate_probabilities = governate_probabilities
        self.physician = Producer(config)
        self.clock = SimClock(datetime(2026, 5, 29), seconds_per_day=seconds_per_day)
        self.false_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        ).private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ).decode('utf-8')

    def tick(self):
        if self.clock.maybe_advance():
            print(f"[Physician] Simulation date → {self.clock.date_str()}")


    def write_prescription(self,use_custom_key=False):
        # assuming creation date is from now
        # and the default duration of any prescription is 30 days
        creation_date = self.clock.current_date
        expiry_date = creation_date + timedelta(days=30)

        # select random medicine
        selected_medicine = random.choice(self.medicine_keys)

        # get all physicians and patients that match the highest probably selected governate
        selected_governate = random.choices(self.governate_names, weights=self.governate_probabilities, k=1)[0]
        selected_physicians = [item for item in self.physicians if item.get('governorate') == selected_governate]
        # selected_patients = [item for item in self.patients if item.get('governorate') == selected_governate]
        

        selected_patients = self.patients
        # select random one from both physicians and patients
        selected_physician = random.choice(selected_physicians)
        selected_patient = random.choice(selected_patients)

        # build prescription
        prescription = {
            'prescription_id': str(uuid.uuid4().int),
            'creation_date': str(creation_date),
            'expiry_date': str(expiry_date),
            'prescription_status': 'NOT-DISPENSED',
            'patient_info': {
                'ssn': str(selected_patient['ssn']),
                'name': str(selected_patient['name']),
            },
            'drug_info': {
                'name': str(selected_medicine),
                'frequency': str(random.randint(1, self.medicines[selected_medicine]['max_number_per_patient'])),
            },
            'physician_info': {
                'ssn': str(selected_physician['ssn']),
                'name': str(selected_physician['name']),
            }
        }

        # sign on message
        prescription_encoding = json.dumps(prescription).encode('utf8')
        if use_custom_key:
            sig = sign(self.false_key, prescription_encoding)
            print(f"[Fraud Alert] Physician {selected_physician['name']} generating prescription with an invalid signature.")
        else:
            sig = sign(selected_physician['private_key'], prescription_encoding)
        prescription['sign'] = sig

        # encode the signed prescription
        signed_prescription_encoding = json.dumps(prescription).encode('utf8')

        return signed_prescription_encoding

    def produce(self, topic, value):
        self.physician.produce(
            topic=topic,
            value=value,
            callback=delivery_report
        )

        self.physician.flush()

    def inject_poisson_fraud(self, topic, lambda_rate=0.05):
        num_frauds_this_tick = np.random.poisson(lambda_rate)
        if num_frauds_this_tick == 0:
            return

        for _ in range(num_frauds_this_tick):
            try:
                fraud_encoding = self.write_prescription(use_custom_key=True)
                self.produce(topic, fraud_encoding)
            except Exception as e:
                print(f"[Fraud Failure] Cryptographic impersonation failed: {e}")

    def run_prescription_service(self, topic):
        print(f"🚀 Prescription Service started on topic: {topic}")
        while True:
            try:
                self.tick()
                prescription_encoding = self.write_prescription()
                self.produce(topic, prescription_encoding)
                self.inject_poisson_fraud(topic, lambda_rate=0.05)
                time.sleep(1)
            except Exception as e:
                print(f"Error in Prescription Service: {e}")


if __name__ == "__main__":
    # load physicians
    physicians = read_csv_file('../setup_files/physicians.csv')

    # load patients
    patients = read_csv_file('../setup_files/patients.csv')[:100000]

    # load medicine
    medicines = read_json_file('../medicine.json')
    medicine_keys = list(medicines.keys())

    # load governates data
    governates_data = read_csv_file('../setup_files/governorates_data.csv')
    governate_names = [item["name"] for item in governates_data]
    governate_probabilities = [float(item['precentage']) for item in governates_data]

    physician = Physician(
        physician_producer_config(),
        physicians,
        patients,
        medicines,
        medicine_keys,
        governate_names,
        governate_probabilities
    )

    print("🚀 Physician Service started...")
    import threading

    PRESCRIPTION_GENERATION_RATE = 1.0
    FRAUD_INJECTION_RATE = 50.0

    def prescription_thread():
        while True:
            try:
                physician.tick()
                prescription_encoding = physician.write_prescription()
                physician.produce(prescription_generation_topic(), prescription_encoding)
                time.sleep(PRESCRIPTION_GENERATION_RATE)
            except Exception as e:
                print(f"Error in prescription thread: {e}")

    def fraud_thread():
        while True:
            try:
                physician.inject_poisson_fraud(prescription_generation_topic(), lambda_rate=0.05)
                time.sleep(FRAUD_INJECTION_RATE)
            except Exception as e:
                print(f"Error in fraud thread: {e}")

    t1 = threading.Thread(target=prescription_thread, daemon=True)
    t2 = threading.Thread(target=fraud_thread, daemon=True)

    t1.start()
    t2.start()

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("Shutting down")