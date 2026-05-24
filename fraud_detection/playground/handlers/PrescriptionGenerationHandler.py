from django.db import transaction

from playground.handlers.base import BaseHandler

from playground.handlers.handler_result import HandlerResult
from playground.models import Patient, Medicine, Physician, Prescription
class PrescriptionGenerationHandler(BaseHandler):
    def validate(self, msg: dict):
        self._require(msg, 'prescription_id', 'creation_date', 'expiry_date',
                'prescription_status', 'patient_info', 'drug_info', 'physician_info')

        self._require(msg['patient_info'], 'ssn', 'name')
        self._require(msg['drug_info'], 'name', 'frequency')
        self._require(msg['physician_info'], 'ssn', 'name')

        try:
            int(msg['drug_info']['frequency'])
        except (ValueError, TypeError):
            raise ValueError('frequency must be an integer')

    def handle(self, msg:dict, result: HandlerResult):
        patient = Patient.objects.filter(ssn=msg['patient_info']['ssn']).first()
        medicine = Medicine.objects.filter(name=msg['drug_info']['name']).first()
        physician = Physician.objects.filter(ssn=msg['physician_info']['ssn']).first()
        with transaction.atomic():
            prescription = Prescription.objects.create(
                prescription_id = msg['prescription_id'],
                creation_date = msg['creation_date'],
                expiry_date = msg['expiry_date'],
                status = msg['prescription_status'],
                patient = patient,
                physician = physician,
                medicine = medicine,
                frequency = int(msg['drug_info']['frequency']),
            )

        result.stream_id = prescription.id
