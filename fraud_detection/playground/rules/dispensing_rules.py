# rules/dispensing_rules.py
# Stream type: 'dispensing'
# Message fields: pharmacy_id, pharmacy_name, prescription_id,
#   patient_ssn, medicine, signed_date, frequency,
#   ssn_list, prescription_status, sign

from enums.severity import Severity
from playground.handlers.handler_result import HandlerResult
from .base_rule import BaseRule


class PrescriptionNotFoundDispensingRule(BaseRule):
    """
    DE-001 — prescription_id not found in prescriptions table.
    Blocks storage: FK to prescriptions would fail.
    """
    rule_id    = 'DE-001'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Prescription

        rx_id = event.get('prescription_id')
        if not rx_id:
            return

        if not Prescription.objects.filter(prescription_id=rx_id).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':          'Prescription not found',
                'prescription_id': rx_id,
            })


class WrongPatientDispensingRule(BaseRule):
    """
    DE-002 — Dispensing to a patient different from the one on the prescription.
    Does not block storage — recorded as a critical fraud signal.
    """
    rule_id    = 'DE-002'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Prescription, Patient

        rx_id       = event.get('prescription_id')
        patient_ssn = event.get('patient_ssn')

        rx      = Prescription.objects.filter(prescription_id=rx_id).select_related('patient').first()
        patient = Patient.objects.filter(ssn=patient_ssn).first()

        if not rx or not patient:
            return  # DE-001 / DE-004 already cover these

        if rx.patient_id != patient.id:
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':               'Dispensing to patient not named on prescription',
                'prescription_patient': rx.patient.ssn,
                'dispensed_to_patient': patient_ssn,
                'prescription_id':      rx_id,
            })


class UnregisteredPharmacyDispensingRule(BaseRule):
    """
    DE-003 — pharmacy_id not found in pharmacies table.
    Blocks storage: FK to pharmacies would fail.
    """
    rule_id    = 'DE-003'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Pharmacy

        pharmacy_id = event.get('pharmacy_id')
        if not pharmacy_id:
            return

        if not Pharmacy.objects.filter(id=pharmacy_id).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':      'Pharmacy not found by id',
                'pharmacy_id': pharmacy_id,
            })


class UnregisteredPatientDispensingRule(BaseRule):
    """
    DE-004 — patient_ssn not found in patients table.
    Blocks storage: FK to patients would fail.
    """
    rule_id    = 'DE-004'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Patient

        ssn = event.get('patient_ssn')
        if not ssn:
            return

        if not Patient.objects.filter(ssn=ssn).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':      'Patient SSN not found in registry',
                'patient_ssn': ssn,
            })


class WrongMedicineDispensingRule(BaseRule):
    """
    DE-005 — Medicine dispensed does not match the medicine on the prescription.
    Does not block storage — logged as a high-severity fraud signal.
    """
    rule_id    = 'DE-005'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Prescription, Medicine

        rx_id    = event.get('prescription_id')
        med_name = event.get('medicine')

        rx       = Prescription.objects.filter(prescription_id=rx_id).select_related('medicine').first()
        medicine = Medicine.objects.filter(name=med_name).first()

        if not rx or not medicine:
            return

        if rx.medicine_id != medicine.id:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':                'Dispensed medicine does not match prescription',
                'prescription_medicine': rx.medicine.name,
                'dispensed_medicine':    med_name,
                'prescription_id':       rx_id,
            })


class PrescriptionAlreadyDispensedRule(BaseRule):
    """
    DE-006 — Prescription status is already DISPENSED.
    Does not block storage — logged as a high-severity fraud signal.
    """
    rule_id    = 'DE-006'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Prescription

        rx_id = event.get('prescription_id')
        rx    = Prescription.objects.filter(prescription_id=rx_id).first()

        if rx and rx.status == Prescription.Status.DISPENSED:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':          'Prescription is already fully dispensed',
                'prescription_id': rx_id,
            })


class FrequencyExceedsPrescribedRule(BaseRule):
    """
    DE-007 — Dispensed frequency exceeds what was prescribed.
    Does not block storage — policy violation, logged for review.
    """
    rule_id    = 'DE-007'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Prescription

        rx_id = event.get('prescription_id')
        try:
            dispensed_freq = int(event.get('frequency', 0))
        except (ValueError, TypeError):
            return

        rx = Prescription.objects.filter(prescription_id=rx_id).first()
        if not rx:
            return

        if dispensed_freq > rx.frequency:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':               'Dispensed frequency exceeds prescribed frequency',
                'prescribed_frequency': rx.frequency,
                'dispensed_frequency':  dispensed_freq,
                'prescription_id':      rx_id,
            })


class UnknownSSNsInDispensingRule(BaseRule):
    """
    DE-008 — One or more SSNs in ssn_list not found in master_cartons.
    Blocks storage: cannot link dispensing event to non-existent cartons.
    """
    rule_id    = 'DE-008'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import MasterCarton

        ssn_list = event.get('ssn_list', [])
        if not ssn_list:
            return

        found = set(
            MasterCarton.objects.filter(serial_number__in=ssn_list)
            .values_list('serial_number', flat=True)
        )
        missing = [s for s in ssn_list if s not in found]

        if missing:
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':       'SSNs in ssn_list not found in master_cartons',
                'missing_ssns': missing,
                'prescription_id': event.get('prescription_id'),
            })


class CartonsNotAtPharmacyRule(BaseRule):
    """
    DE-009 — Cartons in ssn_list are not currently held by a pharmacy.
    Blocks storage: dispensing from wrong location corrupts custody chain.
    """
    rule_id    = 'DE-009'
    applies_to = {'dispensing'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import MasterCarton

        ssn_list = event.get('ssn_list', [])
        if not ssn_list:
            return

        wrong = list(
            MasterCarton.objects.filter(serial_number__in=ssn_list)
            .exclude(current_holder='PHARMACY')
            .values_list('serial_number', flat=True)
        )

        if wrong:
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':         'Cartons are not currently held by a pharmacy',
                'carton_ssns':    wrong,
                'prescription_id': event.get('prescription_id'),
            })
