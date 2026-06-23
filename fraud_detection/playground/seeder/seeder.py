import json
import csv
import os

from playground.models import Factory, Stock, Pharmacy, Medicine, MedicineTargetDisease, Patient, Physician
from django.db import transaction


BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')


def load_json(filename: str):
    with open(os.path.join(BASE_DIR, filename), 'r', encoding='utf-8') as f:
        return json.load(f)


def load_csv(filename: str):
    with open(os.path.join(BASE_DIR, filename), 'r', encoding='utf-8') as f:
        return list(csv.DictReader(f))


# ── JSON seeders ──────────────────────────────────────────────

def seed_factories():
    data = load_json('new_factories.json')
    created = skipped = 0

    with transaction.atomic():
        for item in data:
            name = f"{item['name']}_{item['id']}"
            _, was_created = Factory.objects.get_or_create(
                name=name,
                defaults={
                    'governorate': item['governorate'],
                    'region':      item['region'],
                },
            )
            if was_created:
                created += 1
            else:
                skipped += 1

    print(f'[factories]   created={created}  skipped={skipped}')


def seed_stocks():
    data = load_json('new_distributors.json')
    created = skipped = 0

    with transaction.atomic():
        for item in data:
            name = f"{item['name']}_{item['id']}"
            _, was_created = Stock.objects.get_or_create(
                name=name,
                defaults={
                    'governorate': item['governorate'],
                    'region':      item['region'],
                },
            )
            if was_created:
                created += 1
            else:
                skipped += 1

    print(f'[stocks]      created={created}  skipped={skipped}')


def seed_medicines():
    data = load_json('medicine.json')
    med_created = med_skipped = disease_created = disease_skipped = 0

    with transaction.atomic():
        for med_name, details in data.items():
            medicine, was_created = Medicine.objects.get_or_create(
                name=med_name,
                defaults={
                    'effective_ingredient':          details['effective_ingredient'],
                    'description_and_primary_usage': details.get('description_and_primary_usage', ''),
                    'max_number_per_patient':        details['max_number_per_patient'],
                    'max_number_per_stock':          details['max_number_per_stock'],
                    'max_number_per_pharmacy':       details['max_number_per_pharmacy'],
                },
            )
            if was_created:
                med_created += 1
            else:
                med_skipped += 1

            for disease in details.get('target_diseases', []):
                _, d_created = MedicineTargetDisease.objects.get_or_create(
                    medicine=medicine,
                    disease=disease,
                )
                if d_created:
                    disease_created += 1
                else:
                    disease_skipped += 1

    print(f'[medicines]   created={med_created}  skipped={med_skipped}')
    print(f'[diseases]    created={disease_created}  skipped={disease_skipped}')


# ── CSV seeders ───────────────────────────────────────────────

def seed_pharmacies():
    # columns: id, name, governorate, region, private_key, public_key
    rows = load_csv('pharmacies.csv')
    created = skipped = 0

    with transaction.atomic():
        for row in rows:
            name = f"{row['name']}_{row['id']}"
            _, was_created = Pharmacy.objects.get_or_create(
                name=name,
                defaults={
                    'governorate': row['governorate'],
                    'region':      row['region'],
                },
            )
            if was_created:
                created += 1
            else:
                skipped += 1

    print(f'[pharmacies]  created={created}  skipped={skipped}')


def seed_patients():
    # columns: id, ssn, name, governorate, region
    rows = load_csv('patients.csv')
    created = skipped = 0

    with transaction.atomic():
        for row in rows:
            if created == 1000:
                break
            _, was_created = Patient.objects.get_or_create(
                ssn=row['ssn'],
                defaults={
                    'name':        row['name'],
                    'governorate': row['governorate'],
                    'region':      row['region'],
                },
            )
            if was_created:
                created += 1
            else:
                skipped += 1

    print(f'[patients]    created={created}  skipped={skipped}')


def seed_physicians():
    # columns: id, ssn, name, governorate, region, private_key, public_key
    rows = load_csv('physicians.csv')
    created = skipped = 0

    with transaction.atomic():
        for row in rows:
            _, was_created = Physician.objects.get_or_create(
                ssn=row['ssn'],
                defaults={
                    'name':        row['name'],
                    'governorate': row['governorate'],
                    'region':      row['region'],
                },
            )
            if was_created:
                created += 1
            else:
                skipped += 1

    print(f'[physicians]  created={created}  skipped={skipped}')


# ── Entry point ───────────────────────────────────────────────

def run():
    print('Starting database seeding...\n')
    seed_factories()
    seed_stocks()
    seed_pharmacies()
    seed_medicines()
    seed_physicians()
    seed_patients()
    print('\nSeeding complete.')