# rules/pharmacy_order_rules.py
# Stream type: 'pharmacy_order'
# Message fields: pharmacy, nonce, stock, medicine_name,
#                 quantity, order_date, order_id, sign

from enums.severity import Severity
from playground.handlers.handler_result import HandlerResult
from .base_rule import BaseRule


class DuplicatePharmacyOrderIdRule(BaseRule):
    """
    PO-001 — order_id must be unique across all pharmacy_orders.
    Blocks storage: UNIQUE constraint on pharmacy_orders.order_id.
    """
    rule_id    = 'PO-001'
    applies_to = {'pharmacy_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import PharmacyOrder

        order_id = event.get('order_id')
        if not order_id:
            return

        existing = PharmacyOrder.objects.filter(order_id=order_id).first()
        if existing:
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':               'Duplicate order_id',
                'order_id':             order_id,
                'original_order_db_id': existing.id,
                'original_pharmacy':    existing.pharmacy.name,
                'original_date':        str(existing.order_date),
            })


class UnregisteredPharmacyOrderRule(BaseRule):
    """
    PO-002 — Pharmacy placing the order is not in the registry.
    Blocks storage: FK to pharmacies would fail.
    """
    rule_id    = 'PO-002'
    applies_to = {'pharmacy_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Pharmacy

        pharmacy_name = event.get('pharmacy')
        if not pharmacy_name:
            return

        if not Pharmacy.objects.filter(name=pharmacy_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':   'Pharmacy not found in registry',
                'pharmacy': pharmacy_name,
            })


class UnregisteredStockPharmacyOrderRule(BaseRule):
    """
    PO-003 — Stock receiving the order is not in the registry.
    Blocks storage: FK to stocks would fail.
    """
    rule_id    = 'PO-003'
    applies_to = {'pharmacy_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Stock

        stock_name = event.get('stock')
        if not stock_name:
            return

        if not Stock.objects.filter(name=stock_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason': 'Stock not found in registry',
                'stock':  stock_name,
            })


class UnknownMedicinePharmacyOrderRule(BaseRule):
    """
    PO-004 — Medicine in the order is not in the catalogue.
    Blocks storage: FK to medicines would fail.
    """
    rule_id    = 'PO-004'
    applies_to = {'pharmacy_order'}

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


class QuantityExceedsMaxPerPharmacyRule(BaseRule):
    """
    PO-005 — Ordered quantity exceeds medicine's max_number_per_pharmacy.
    Does not block storage — policy violation, not a DB constraint.
    """
    rule_id    = 'PO-005'
    applies_to = {'pharmacy_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Medicine

        med_name = event.get('medicine_name')
        try:
            qty = int(event.get('quantity', 0))
        except (ValueError, TypeError):
            return

        medicine = Medicine.objects.filter(name=med_name).first()
        if not medicine:
            return

        if qty > medicine.max_number_per_pharmacy:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':                  'Ordered quantity exceeds max_number_per_pharmacy',
                'medicine':                med_name,
                'ordered_qty':             qty,
                'max_number_per_pharmacy': medicine.max_number_per_pharmacy,
                'overage':                 qty - medicine.max_number_per_pharmacy,
            })


class InvalidQuantityPharmacyOrderRule(BaseRule):
    """
    PO-006 — Quantity must be a positive integer.
    Blocks storage: CHECK constraint violation.
    """
    rule_id    = 'PO-006'
    applies_to = {'pharmacy_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        try:
            qty = int(event.get('quantity', 0))
        except (ValueError, TypeError):
            qty = 0

        if qty <= 0:
            result.success = False
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':   'Quantity must be a positive integer',
                'quantity': event.get('quantity'),
                'order_id': event.get('order_id'),
            })
