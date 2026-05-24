# rules/stock_order_rules.py
# Stream type: 'stock_order'
# Message fields: stock, nonce, factory, medicine_name,
#                 quantity, order_date, order_id, sign

from enums.severity import Severity
from playground.handlers.handler_result import HandlerResult
from .base_rule import BaseRule


class DuplicateStockOrderIdRule(BaseRule):
    """
    SO-001 — order_id must be unique across all stock_orders.
    Blocks storage: UNIQUE constraint on stock_orders.order_id.
    """
    rule_id    = 'SO-001'
    applies_to = {'stock_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import StockOrder

        order_id = event.get('order_id')
        if not order_id:
            return

        existing = StockOrder.objects.filter(order_id=order_id).first()
        if existing:
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':              'Duplicate order_id',
                'order_id':            order_id,
                'original_order_db_id': existing.id,
                'original_stock':      existing.stock.name,
                'original_date':       str(existing.order_date),
            })


class UnregisteredStockOrderRule(BaseRule):
    """
    SO-002 — Stock placing the order is not in the registry.
    Blocks storage: FK to stocks would fail.
    """
    rule_id    = 'SO-002'
    applies_to = {'stock_order'}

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


class UnregisteredFactoryOrderRule(BaseRule):
    """
    SO-003 — Factory receiving the order is not in the registry.
    Blocks storage: FK to factories would fail.
    """
    rule_id    = 'SO-003'
    applies_to = {'stock_order'}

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


class UnknownMedicineOrderRule(BaseRule):
    """
    SO-004 — Medicine in the order is not in the catalogue.
    Blocks storage: FK to medicines would fail.
    """
    rule_id    = 'SO-004'
    applies_to = {'stock_order'}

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


class NonceReuseStockOrderRule(BaseRule):
    """
    SO-005 — Nonce already used in a previous stock_order (replay attack).
    Does not block storage — order_id is the real uniqueness key.
    """
    rule_id    = 'SO-005'
    applies_to = {'stock_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import StockOrder

        nonce = event.get('nonce')
        if not nonce:
            return

        # nonce is not stored in DB currently — look it up via raw_event JSON field
        # if you store raw_event; otherwise skip. Using order_id as proxy check.
        # For a proper nonce store, use a Redis SET or a dedicated nonce table.
        # Here we check if any existing order carries the same nonce in raw_event.
        existing = StockOrder.objects.filter(
            # raw_event is not on this model — this rule is a placeholder
            # Replace with: NonceLog.objects.filter(nonce=nonce).exists()
            order_id=f'__nonce_check_{nonce}'   # will never match — safe no-op placeholder
        ).exists()

        # Practical implementation: maintain a nonce table or Redis set
        # and check membership there. Flagging here as a reminder.


class QuantityExceedsMaxPerStockRule(BaseRule):
    """
    SO-006 — Ordered quantity exceeds medicine's max_number_per_stock.
    Does not block storage — it is a policy violation, not a DB constraint.
    """
    rule_id    = 'SO-006'
    applies_to = {'stock_order'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Medicine

        med_name = event.get('medicine_name')
        try:
            qty = int(event.get('quantity', 0))
        except (ValueError, TypeError):
            return

        medicine = Medicine.objects.filter(name=med_name).first()
        if not medicine:
            return  # MC-004 already flagged this

        if qty > medicine.max_number_per_stock:
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':               'Ordered quantity exceeds max_number_per_stock',
                'medicine':             med_name,
                'ordered_qty':          qty,
                'max_number_per_stock': medicine.max_number_per_stock,
                'overage':              qty - medicine.max_number_per_stock,
            })


class InvalidQuantityStockOrderRule(BaseRule):
    """
    SO-007 — Quantity must be a positive integer.
    Blocks storage: CHECK constraint violation.
    """
    rule_id    = 'SO-007'
    applies_to = {'stock_order'}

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
