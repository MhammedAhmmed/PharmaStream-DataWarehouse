from django.db import transaction

from playground.handlers.base import BaseHandler

from playground.handlers.handler_result import HandlerResult
from playground.models import PharmacyOrder, Pharmacy, Stock, Medicine

class PharmacyOrdersHandler(BaseHandler):
    def validate(self, msg: dict):
        self._require(msg, "pharmacy", "nonce", "stock", "medicine_name",
                            "quantity", "order_date", "order_id", 'sign')

        try:
            int(msg["quantity"])
        except (ValueError, TypeError):
            raise ValueError("quantity must be an integer")
    def handle(self, msg:dict, result: HandlerResult):
        pharmacy = Pharmacy.objects.filter(name=msg["pharmacy"]).first()
        stock = Stock.objects.filter(name=msg["stock"]).first()
        medicine = Medicine.objects.filter(name=msg["medicine_name"]).first()

        with transaction.atomic():
            order = PharmacyOrder.objects.create(
            order_id=msg["order_id"],
            pharmacy = pharmacy,
            stock = stock,
            medicine = medicine,
            quantity = int(msg["quantity"]),
            order_date = msg['order_date'],
            )
        result.stream_id = order.id
