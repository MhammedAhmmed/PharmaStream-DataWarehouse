from django.db import transaction

from playground.models import MasterCarton, CartonCustody, Factory, Medicine
from playground.handlers.base import BaseHandler
from playground.handlers.handler_result import HandlerResult


class MedicineProductionHandler(BaseHandler):

    def validate(self, msg: dict):
        self._require(msg, 'medicine_name', 'factory', 'serial_number',
            'production_date', 'expiry_date', 'quantity',
                      )
        try:
            int(msg['quantity'])
        except (ValueError, TypeError):
            raise ValueError('quantity must be a integer')
    def handle(self, msg:dict, result: HandlerResult):
        """Write to DB."""
        factory = Factory.objects.filter(name=msg['factory']).first()
        medicine = Medicine.objects.filter(name=msg['medicine_name']).first()
        with transaction.atomic():
            carton = MasterCarton.objects.create(
                medicine=medicine,
                factory=factory,
                serial_number=msg['serial_number'],
                production_date=msg['production_date'],
                expiry_date=msg['expiry_date'],
                quantity=msg['quantity'],
                current_holder=MasterCarton.Holder.FACTORY
            )
            CartonCustody.objects.create(
                ssn=msg['serial_number'],
                factory=factory,
                stock=None,
                pharmacy=None
            )
            result.stream_id = carton.id