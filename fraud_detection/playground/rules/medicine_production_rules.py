# rules/medicine_production_rules.py
# Stream type: 'medicine_production'
# Message fields: medicine_name, factory, serial_number,
#                 production_date, expiry_date, quantity, sign

from datetime import date

from enums.severity import Severity
from playground.handlers.handler_result import  HandlerResult
from .base_rule import BaseRule


class DuplicateSerialNumberRule(BaseRule):
    """
    MC-001 — A serial number must be globally unique across all master_cartons.
    Blocks storage: duplicate SSN would violate the UNIQUE constraint.
    """
    rule_id    = 'MC-001'
    applies_to = {'medicine_production'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import MasterCarton

        ssn = event.get('serial_number')
        if not ssn:
            return  # caught by handler validation

        existing = MasterCarton.objects.filter(serial_number=ssn).first()
        if existing:
            result.success = False   # blocks DB insert — UNIQUE violation
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':              'Duplicate serial number — carton already exists',
                'serial_number':       ssn,
                'original_carton_id':  existing.id,
                'original_factory':    existing.factory.name,
                'original_production': str(existing.production_date),
            })


class UnregisteredFactoryProductionRule(BaseRule):
    """
    MC-002 — Medicine created by a factory not in the registry.
    Blocks storage: FK to factories would fail.
    """
    rule_id    = 'MC-002'
    applies_to = {'medicine_production'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Factory

        factory_name = event.get('factory')
        if not factory_name:
            return

        if not Factory.objects.filter(name=factory_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':  'Factory not found in registry',
                'factory': factory_name,
            })


class UnknownMedicineProductionRule(BaseRule):
    """
    MC-003 — Medicine type not in the catalogue.
    Blocks storage: FK to medicines would fail.
    """
    rule_id    = 'MC-003'
    applies_to = {'medicine_production'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Medicine

        med_name = event.get('medicine_name')
        if not med_name:
            return

        if not Medicine.objects.filter(name=med_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':        'Medicine not found in catalogue',
                'medicine_name': med_name,
            })


class ExpiryBeforeProductionRule(BaseRule):
    """
    MC-004 — Expiry date must be strictly after production date.
    Does not block storage (date is stored as-is), but is a strong fraud signal.
    """
    rule_id    = 'MC-004'
    applies_to = {'medicine_production'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        try:
            production = date.fromisoformat(event['production_date'])
            expiry     = date.fromisoformat(event['expiry_date'])
        except (KeyError, ValueError):
            return

        if expiry <= production:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':          'Expiry date is not after production date',
                'production_date': str(production),
                'expiry_date':     str(expiry),
                'serial_number':   event.get('serial_number'),
            })


class AlreadyExpiredAtProductionRule(BaseRule):
    """
    MC-005 — Carton is already expired as of today at time of production event.
    """
    rule_id    = 'MC-005'
    applies_to = {'medicine_production'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        try:
            expiry = date.fromisoformat(event['expiry_date'])
        except (KeyError, ValueError):
            return

        if expiry < date.today():
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':        'Carton is already expired at time of production event',
                'expiry_date':   str(expiry),
                'today':         str(date.today()),
                'serial_number': event.get('serial_number'),
            })


class InvalidQuantityProductionRule(BaseRule):
    """
    MC-006 — Quantity must be a positive integer.
    Blocks storage: CHECK constraint violation.
    """
    rule_id    = 'MC-006'
    applies_to = {'medicine_production'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        try:
            qty = int(event.get('quantity', 0))
        except (ValueError, TypeError):
            qty = 0

        if qty <= 0:
            result.success = False
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':        'Quantity must be a positive integer',
                'quantity':      event.get('quantity'),
                'serial_number': event.get('serial_number'),
            })
