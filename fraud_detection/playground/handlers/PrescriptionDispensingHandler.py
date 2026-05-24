from django.db import transaction

from playground.handlers.base import BaseHandler

from playground.handlers.handler_result import HandlerResult
from playground.models import (DispensingEvent, DispensingEventCarton, CartonPatient,
                               MasterCarton, Pharmacy, Patient, Medicine, Prescription)
class PrescriptionDispensingHandler(BaseHandler):
    def validate(self, msg: dict):
        self._require(msg, 'pharmacy_id', 'pharmacy_name', 'prescription_id', 'patient_ssn',
                                'medicine', 'frequency', 'ssn_list', 'prescription_status')

        if not isinstance(msg['ssn_list'], list):
            raise ValueError('ssn_list must be a list')
        if not msg['ssn_list']:
            raise ValueError('ssn_list must not be empty')
        try:
            int(msg['frequency'])
        except (ValueError, TypeError):
            raise ValueError('frequency must be an integer')

    def handle(self, msg:dict, result: HandlerResult):
        pharmacy = Pharmacy.objects.filter(name=msg['pharmacy_name']).first()
        patient = Patient.objects.filter(ssn=msg['patient_ssn']).first()
        medicine = Medicine.objects.filter(name=msg['medicine']).first()
        prescription = Prescription.objects.filter(prescription_id=msg['prescription_id']).first()

        cartons = list(MasterCarton.objects.filter(serial_number__in=msg['ssn_list']))
        with transaction.atomic():
            dispensing = DispensingEvent.objects.create(
                pharmacy=pharmacy,
                prescription = prescription,
                patient = patient,
                medicine = medicine,
                frequency = int(msg['frequency']),
                status = msg['prescription_status'],
            )

            for carton in cartons:
                DispensingEventCarton.objects.create(
                    dispensing=dispensing,
                    carton=carton
                )

                CartonPatient.objects.create(
                    ssn=carton.serial_number,
                    patient=patient
                )

        result.stream_id = dispensing.id



