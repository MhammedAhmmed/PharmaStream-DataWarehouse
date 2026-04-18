from pydantic import BaseModel
from typing import Optional

class MedicineCreation(BaseModel):
    medicine_name: str
    factory: str
    serial_number: str
    production_date: str


class FactoryTransaction(BaseModel):
    source_factory: str
    target_medicine: str
    quantity: int
    target_stock: str
    order_id: str
    date: Optional[str]


class StockOrder(BaseModel):
    stock: str
    medicine_name: str
    quantity: int
    order_date: str
    order_id: int


