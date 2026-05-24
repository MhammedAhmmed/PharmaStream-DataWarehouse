# rules/prescription_rules.py
# Stream type: 'prescription'
# Message fields: prescription_id, creation_date, expiry_date,
#   prescription_status, patient_info{ssn,name},
#   drug_info{name, frequency}, physician_info{ssn,name}, sign

from datetime import date

from enums.severity import Severity
from playground.handlers.handler_result import HandlerResult
from .base_rule import BaseRule


class DuplicatePrescriptionIdRule(BaseRule):
    """
    RX-001 — prescription_id must be unique.
    Blocks storage: UNIQUE constraint on prescriptions.prescription_id.
    """
    rule_id    = 'RX-001'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Prescription

        rx_id = event.get('prescription_id')
        if not rx_id:
            return

        existing = Prescription.objects.filter(prescription_id=rx_id).first()
        if existing:
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':          'Duplicate prescription_id',
                'prescription_id': rx_id,
                'original_db_id':  existing.id,
                'original_patient': existing.patient.ssn,
            })


class UnregisteredPatientRule(BaseRule):
    """
    RX-002 — Patient SSN not in registry.
    Blocks storage: FK to patients would fail.
    """
    rule_id    = 'RX-002'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Patient

        ssn = (event.get('patient_info') or {}).get('ssn')
        if not ssn:
            return

        if not Patient.objects.filter(ssn=ssn).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':      'Patient SSN not found in registry',
                'patient_ssn': ssn,
            })


class UnregisteredPhysicianRule(BaseRule):
    """
    RX-003 — Physician SSN not in registry.
    Blocks storage: FK to physicians would fail.
    """
    rule_id    = 'RX-003'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Physician

        ssn = (event.get('physician_info') or {}).get('ssn')
        if not ssn:
            return

        if not Physician.objects.filter(ssn=ssn).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':        'Physician SSN not found in registry',
                'physician_ssn': ssn,
            })


class UnknownMedicinePrescriptionRule(BaseRule):
    """
    RX-004 — Medicine not in catalogue.
    Blocks storage: FK to medicines would fail.
    """
    rule_id    = 'RX-004'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Medicine

        med_name = (event.get('drug_info') or {}).get('name')
        if not med_name:
            return

        if not Medicine.objects.filter(name=med_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':        'Medicine not found in catalogue',
                'medicine_name': med_name,
            })


class PrescriptionExpiryBeforeCreationRule(BaseRule):
    """
    RX-005 — Expiry date must be strictly after creation date.
    Does not block storage — date anomaly, logged for review.
    """
    rule_id    = 'RX-005'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        try:
            creation = date.fromisoformat(event['creation_date'])
            expiry   = date.fromisoformat(event['expiry_date'])
        except (KeyError, ValueError):
            return

        if expiry <= creation:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':          'Prescription expiry date is not after creation date',
                'creation_date':   str(creation),
                'expiry_date':     str(expiry),
                'prescription_id': event.get('prescription_id'),
            })


class PrescriptionAlreadyExpiredRule(BaseRule):
    """
    RX-006 — Prescription is already expired as of today when it arrives.
    """
    rule_id    = 'RX-006'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        try:
            expiry = date.fromisoformat(event['expiry_date'])
        except (KeyError, ValueError):
            return

        if expiry < date.today():
            result.add_flag(self.rule_id, Severity.MEDIUM, {
                'reason':          'Prescription is already expired',
                'expiry_date':     str(expiry),
                'today':           str(date.today()),
                'prescription_id': event.get('prescription_id'),
            })


class FrequencyExceedsMaxPerPatientRule(BaseRule):
    """
    RX-007 — Prescribed frequency exceeds medicine's max_number_per_patient.
    Does not block storage — policy violation, not a DB constraint.
    """
    rule_id    = 'RX-007'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Medicine

        drug_info = event.get('drug_info') or {}
        med_name  = drug_info.get('name')
        try:
            frequency = int(drug_info.get('frequency', 0))
        except (ValueError, TypeError):
            return

        medicine = Medicine.objects.filter(name=med_name).first()
        if not medicine:
            return

        if frequency > medicine.max_number_per_patient:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':                 'Frequency exceeds max_number_per_patient',
                'medicine':               med_name,
                'frequency':              frequency,
                'max_number_per_patient': medicine.max_number_per_patient,
                'prescription_id':        event.get('prescription_id'),
            })


class InactivePhysicianRule(BaseRule):
    """
    RX-008 — Prescription issued by a physician marked inactive.
    Does not block storage — logged for review.
    """
    rule_id    = 'RX-008'
    applies_to = {'prescription'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Physician

        ssn = (event.get('physician_info') or {}).get('ssn')
        if not ssn:
            return

        physician = Physician.objects.filter(ssn=ssn).first()
        # if physician and not physician.is_active:
        #     result.add_flag(self.rule_id, Severity.HIGH, {
        #         'reason':        'Prescription issued by inactive physician',
        #         'physician_ssn': ssn,
        #         'physician_name': physician.name,
        #         'prescription_id': event.get('prescription_id'),
        #     })
