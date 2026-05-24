# rules/factory_transfer_rules.py
# Stream type: 'factory_transfer'
# Message fields: source_factory, target_medicine, quantity,
#                 ssn_list, target_stock, order_id, date, sign

from enums.severity import Severity
from playground.handlers.handler_result import HandlerResult
from .base_rule import BaseRule


class NoMatchingStockOrderRule(BaseRule):
    """
    FT-001 — Transfer references an order_id not found in stock_orders.
    Does not block storage — transfer is recorded regardless, but orphan transfers are suspicious.
    """
    rule_id    = 'FT-001'
    applies_to = {'factory_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import StockOrder

        order_id = event.get('order_id')
        if not order_id:
            return

        if not StockOrder.objects.filter(order_id=order_id).exists():
            result.add_flag(self.rule_id, Severity.HIGH, {
                'reason':   'No matching stock_order found for this transfer',
                'order_id': order_id,
            })


class FactoryNeverProducedMedicineRule(BaseRule):
    """
    FT-002 — Factory is shipping a medicine it has no production record for.
    Does not block storage — the transfer is logged, but it is a critical signal.
    """
    rule_id    = 'FT-002'
    applies_to = {'factory_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Factory, Medicine, MasterCarton

        factory_name = event.get('source_factory')
        med_name     = event.get('target_medicine')

        factory  = Factory.objects.filter(name=factory_name).first()
        medicine = Medicine.objects.filter(name=med_name).first()

        if not factory or not medicine:
            return  # FK rules will catch these

        produced = MasterCarton.objects.filter(
            factory=factory, medicine=medicine
        ).count()

        if produced == 0:
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':   'Factory has no production record for this medicine',
                'factory':  factory_name,
                'medicine': med_name,
                'shipped':  event.get('quantity'),
            })


class UnregisteredSourceFactoryTransferRule(BaseRule):
    """
    FT-003 — Source factory not in registry.
    Blocks storage: no valid factory to join in carton_custody.
    """
    rule_id    = 'FT-003'
    applies_to = {'factory_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Factory

        factory_name = event.get('source_factory')
        if not factory_name:
            return

        if not Factory.objects.filter(name=factory_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':  'Source factory not found in registry',
                'factory': factory_name,
            })


class UnregisteredTargetStockTransferRule(BaseRule):
    """
    FT-004 — Target stock not in registry.
    Blocks storage: no valid stock to update carton_custody with.
    """
    rule_id    = 'FT-004'
    applies_to = {'factory_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Stock

        stock_name = event.get('target_stock')
        if not stock_name:
            return

        if not Stock.objects.filter(name=stock_name).exists():
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason': 'Target stock not found in registry',
                'stock':  stock_name,
            })


class SSNListCountMismatchRule(BaseRule):
    """
    FT-005 — ssn_list length does not match declared quantity.
    Does not block storage — records actual vs declared for investigation.
    """
    rule_id    = 'FT-005'
    applies_to = {'factory_transfer'}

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


class UnknownSSNsInFactoryTransferRule(BaseRule):
    """
    FT-006 — One or more SSNs in ssn_list not found in master_cartons.
    Blocks storage: cannot link a transfer to non-existent cartons.
    """
    rule_id    = 'FT-006'
    applies_to = {'factory_transfer'}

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


class CartonsNotAtSourceFactoryRule(BaseRule):
    """
    FT-007 — Cartons in ssn_list are not currently held by the source factory.
    Blocks storage: would corrupt custody chain.
    """
    rule_id    = 'FT-007'
    applies_to = {'factory_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Factory, MasterCarton

        factory_name = event.get('source_factory')
        ssn_list     = event.get('ssn_list', [])

        if not ssn_list or not factory_name:
            return

        factory = Factory.objects.filter(name=factory_name).first()
        if not factory:
            return  # FT-003 already flagged

        wrong = list(
            MasterCarton.objects.filter(serial_number__in=ssn_list)
            .exclude(factory=factory, current_holder='FACTORY')
            .values_list('serial_number', flat=True)
        )

        if wrong:
            result.success = False
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':       'Cartons are not currently held by the source factory',
                'carton_ssns':  wrong,
                'factory':      factory_name,
                'order_id':     event.get('order_id'),
            })


class OvershippingFactoryRule(BaseRule):
    """
    FT-008 — Factory is shipping more cartons than it produced for this medicine.
    Does not block storage — but is a critical signal.
    """
    rule_id    = 'FT-008'
    applies_to = {'factory_transfer'}

    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        from playground.models import Factory, Medicine, MasterCarton

        factory_name = event.get('source_factory')
        med_name     = event.get('target_medicine')
        ssn_list     = event.get('ssn_list', [])

        factory  = Factory.objects.filter(name=factory_name).first()
        medicine = Medicine.objects.filter(name=med_name).first()
        if not factory or not medicine:
            return

        produced = MasterCarton.objects.filter(
            factory=factory, medicine=medicine
        ).count()

        already_shipped = MasterCarton.objects.filter(
            factory=factory, medicine=medicine
        ).exclude(current_holder='FACTORY').count()

        to_ship = len(ssn_list)

        if already_shipped + to_ship > produced:
            result.add_flag(self.rule_id, Severity.CRITICAL, {
                'reason':          'Factory shipping more cartons than produced',
                'factory':         factory_name,
                'medicine':        med_name,
                'produced':        produced,
                'already_shipped': already_shipped,
                'to_ship':         to_ship,
                'overage':         (already_shipped + to_ship) - produced,
            })
