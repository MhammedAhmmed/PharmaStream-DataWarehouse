# rules/stock_transfer_rules.py
# Stream type: 'stock_transfer'
# Message fields: source_stock, target_medicine, quantity,
#                 ssn_list, target_pharmacy, order_id, date, sign

from enums.severity import Severity
from playground.handlers.handler_result import HandlerResult
from .base_rule import BaseRule


class NoMatchingPharmacyOrderRule(BaseRule):
    """
    ST-001 — Transfer references an order_id not found in pharmacy_orders.
    Does not block storage — orphan transfers are suspicious but recorded.
    """
    rule_id    = 'ST-001'
    applies_to = {'stock_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import PharmacyOrder

        order_id = event.get('order_id')
        if not order_id:
            return

        if not PharmacyOrder.objects.filter(order_id=order_id).exists():
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':   'No matching pharmacy_order found for this transfer',
                'order_id': order_id,
            })


class StockOvershippingRule(BaseRule):
    """
    ST-002 — Stock is shipping more cartons of this medicine than it currently holds.
    Does not block storage — logged for investigation.
    """
    rule_id    = 'ST-002'
    applies_to = {'stock_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Stock, Medicine, MasterCarton, CartonCustody

        stock_name = event.get('source_stock')
        med_name   = event.get('target_medicine')
        ssn_list   = event.get('ssn_list', [])

        stock    = Stock.objects.filter(name=stock_name).first()
        medicine = Medicine.objects.filter(name=med_name).first()
        if not stock or not medicine:
            return

        currently_held = CartonCustody.objects.filter(
            stock=stock, pharmacy__isnull=True
        ).filter(
            ssn__in=MasterCarton.objects.filter(
                medicine=medicine, current_holder='STOCK'
            ).values_list('serial_number', flat=True)
        ).count()

        to_ship = len(ssn_list)
        if to_ship > currently_held:
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':         'Stock shipping more cartons than it currently holds',
                'stock':          stock_name,
                'medicine':       med_name,
                'currently_held': currently_held,
                'to_ship':        to_ship,
                'overage':        to_ship - currently_held,
            })


class UnregisteredSourceStockTransferRule(BaseRule):
    """
    ST-003 — Source stock not in registry.
    Blocks storage: cannot update carton_custody without a valid stock.
    """
    rule_id    = 'ST-003'
    applies_to = {'stock_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Stock

        stock_name = event.get('source_stock')
        if not stock_name:
            return

        if not Stock.objects.filter(name=stock_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason': 'Source stock not found in registry',
                'stock':  stock_name,
            })


class UnregisteredTargetPharmacyTransferRule(BaseRule):
    """
    ST-004 — Target pharmacy not in registry.
    Blocks storage: cannot update carton_custody without a valid pharmacy.
    """
    rule_id    = 'ST-004'
    applies_to = {'stock_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Pharmacy

        pharmacy_name = event.get('target_pharmacy')
        if not pharmacy_name:
            return

        if not Pharmacy.objects.filter(name=pharmacy_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':   'Target pharmacy not found in registry',
                'pharmacy': pharmacy_name,
            })


class SSNListCountMismatchStockTransferRule(BaseRule):
    """
    ST-005 — ssn_list length does not match declared quantity.
    """
    rule_id    = 'ST-005'
    applies_to = {'stock_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        ssn_list = event.get('ssn_list', [])
        try:
            qty = int(event.get('quantity', 0))
        except (ValueError, TypeError):
            return

        if len(ssn_list) != qty:
            result.add_flag(self.rule_id, Severity.MEDIUM, {
                'reason':         'ssn_list length does not match declared quantity',
                'declared_qty':   qty,
                'ssn_list_count': len(ssn_list),
                'order_id':       event.get('order_id'),
            })


class UnknownSSNsInStockTransferRule(BaseRule):
    """
    ST-006 — One or more SSNs in ssn_list not found in master_cartons.
    Blocks storage: cannot link a transfer to non-existent cartons.
    """
    rule_id    = 'ST-006'
    applies_to = {'stock_transfer'}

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
                'order_id':     event.get('order_id'),
            })


class CartonsNotAtSourceStockRule(BaseRule):
    """
    ST-007 — Cartons in ssn_list are not currently held by the source stock.
    Blocks storage: would corrupt custody chain.
    """
    rule_id    = 'ST-007'
    applies_to = {'stock_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import MasterCarton

        ssn_list = event.get('ssn_list', [])
        if not ssn_list:
            return

        wrong = list(
            MasterCarton.objects.filter(serial_number__in=ssn_list)
            .exclude(current_holder='STOCK')
            .values_list('serial_number', flat=True)
        )

        if wrong:
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':      'Cartons are not currently at a stock (wrong current_holder)',
                'carton_ssns': wrong,
                'order_id':    event.get('order_id'),
            })
