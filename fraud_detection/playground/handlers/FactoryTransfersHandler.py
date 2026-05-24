from django.db import transaction

from playground.handlers.handler_result import HandlerResult
from playground.handlers.base import BaseHandler
from playground.models import (FactoryTransfer, FactoryTransferCarton,
                               CartonCustody, Stock, MasterCarton)

class FactoryTransfersHandler(BaseHandler):

    def validate(self, msg: dict):
        self._require(msg,
                      'source_factory', 'target_medicine', 'quantity',
                      'ssn_list', 'target_stock', 'order_id', 'date',
                      )
        if not isinstance(msg['ssn_list'], list):
            raise ValueError('ssn_list must be a list')
        if not msg['ssn_list']:
            raise ValueError('ssn_list must not be empty')
        try:
            int(msg['quantity'])
        except (ValueError, TypeError):
            raise ValueError('quantity must be an integer')

    def handle(self, msg: dict, result: HandlerResult):
        # ── Resolve entities ──────────────────────────────────
        ssn_list = msg['ssn_list']
        stock = Stock.objects.filter(name=msg['target_stock']).first()
        with transaction.atomic():
            transfer = FactoryTransfer.objects.create(
                order_id=msg['order_id'],
                quantity=int(msg['quantity']),
                transfer_date=msg['date']
            )

            cartons = list(MasterCarton.objects.filter(serial_number__in=ssn_list))
            found_ssns  = {c.serial_number for c in cartons}
            missing_ssns = [s for s in ssn_list if s not in found_ssns]

            for carton in cartons:
                FactoryTransferCarton.objects.create(
                    transfer=transfer,
                    carton=carton,
                )
                # Update holder
                carton.current_holder = MasterCarton.Holder.STOCK
                carton.save(update_fields=['current_holder'])

                CartonCustody.objects.filter(ssn=carton.serial_number).update(stock=stock)
            result.stream_id = transfer.id
