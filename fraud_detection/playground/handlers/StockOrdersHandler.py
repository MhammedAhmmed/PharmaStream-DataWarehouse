from django.db import transaction

from playground.handlers.handler_result import HandlerResult
from playground.handlers.base import BaseHandler
from playground.models import StockOrder, Stock, Factory, Medicine


class StockOrdersHandler(BaseHandler):
    def validate(self, msg: dict):
        self._require(msg,  "stock", "nonce", "factory",
                      "medicine_name", "quantity", "order_date", "order_id")
        try:
            int(msg["quantity"])
        except (ValueError, TypeError):
            raise ValueError("quantity must be an integer")

    def handle(self, msg:dict, result: HandlerResult):
        stock = Stock.objects.filter(name=msg["stock"]).first()
        factory = Factory.objects.filter(name=msg["factory"]).first()
        medicine = Medicine.objects.filter(name=msg["medicine_name"]).first()

        with transaction.atomic():
            order = StockOrder.objects.create(
                order_id=msg["order_id"],
                stock = stock,
                factory = factory,
                medicine = medicine,
                quantity = int(msg["quantity"]),
                order_date = msg["order_date"]
            )
        result.stream_id = order.id