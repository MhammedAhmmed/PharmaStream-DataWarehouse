from enum import Enum

class EventType(str, Enum):
    MEDICINE_CREATION = 'medicine_creation.results'
    STOCK_ORDER = 'stock_order.results'
    FACTORY_TO_STOCK = 'factory_transaction.results'
    PHARMACY_ORDER = 'pharmacy_order.results'
    STOCK_TO_PHARMACY = 'stock_pharmacy_txn.results'
    PRESCRIPTION = 'prescription.results'
    PRESCRIPTION_DISPENSING = 'dispensing.results'

    @classmethod
    def absolute(cls, value: str) -> str:
        """Looks up the absolute name for a given raw string value safely."""
        absolute_map = {
            'medicine_creation.results': 'medicine_production',
            'stock_order.results': 'stock_order',
            'factory_transaction.results': 'factory_transfer',
            'pharmacy_order.results': 'pharmacy_order',
            'stock_pharmacy_txn.results': 'stock_transfer',
            'prescription.results': 'prescription',
            'dispensing.results': 'dispensing'
        }
        return absolute_map.get(value)
