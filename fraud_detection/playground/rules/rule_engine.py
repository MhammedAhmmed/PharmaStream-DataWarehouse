from enums.event_type import EventType
from playground.handlers.base import HandlerResult

from .medicine_production_rules import (
    DuplicateSerialNumberRule,
    UnregisteredFactoryProductionRule,
    UnknownMedicineProductionRule,
    ExpiryBeforeProductionRule,
    AlreadyExpiredAtProductionRule,
    InvalidQuantityProductionRule,
)
from .stock_order_rules import (
    DuplicateStockOrderIdRule,
    UnregisteredStockOrderRule,
    UnregisteredFactoryOrderRule,
    UnknownMedicineOrderRule,
    NonceReuseStockOrderRule,
    QuantityExceedsMaxPerStockRule,
    InvalidQuantityStockOrderRule,
)
from .factory_transfer_rules import (
    NoMatchingStockOrderRule,
    FactoryNeverProducedMedicineRule,
    UnregisteredSourceFactoryTransferRule,
    UnregisteredTargetStockTransferRule,
    SSNListCountMismatchRule,
    UnknownSSNsInFactoryTransferRule,
    CartonsNotAtSourceFactoryRule,
    OvershippingFactoryRule,
)
from .pharmacy_order_rules import (
    DuplicatePharmacyOrderIdRule,
    UnregisteredPharmacyOrderRule,
    UnregisteredStockPharmacyOrderRule,
    UnknownMedicinePharmacyOrderRule,
    QuantityExceedsMaxPerPharmacyRule,
    InvalidQuantityPharmacyOrderRule,
)
from .stock_transfer_rules import (
    NoMatchingPharmacyOrderRule,
    StockOvershippingRule,
    UnregisteredSourceStockTransferRule,
    UnregisteredTargetPharmacyTransferRule,
    SSNListCountMismatchStockTransferRule,
    UnknownSSNsInStockTransferRule,
    CartonsNotAtSourceStockRule,
)
from .prescription_rules import (
    DuplicatePrescriptionIdRule,
    UnregisteredPatientRule,
    UnregisteredPhysicianRule,
    UnknownMedicinePrescriptionRule,
    PrescriptionExpiryBeforeCreationRule,
    PrescriptionAlreadyExpiredRule,
    FrequencyExceedsMaxPerPatientRule,
    InactivePhysicianRule,
)
from .dispensing_rules import (
    PrescriptionNotFoundDispensingRule,
    WrongPatientDispensingRule,
    UnregisteredPharmacyDispensingRule,
    UnregisteredPatientDispensingRule,
    WrongMedicineDispensingRule,
    PrescriptionAlreadyDispensedRule,
    FrequencyExceedsPrescribedRule,
    UnknownSSNsInDispensingRule,
    CartonsNotAtPharmacyRule,
)

from .base_rule import BaseRule

ALL_RULES: list[BaseRule] = [
    # ── medicine_production ──────────────────────────────────
    # Blocking (DB integrity) first, then policy checks
    DuplicateSerialNumberRule(),  # MC-001 blocks
    UnregisteredFactoryProductionRule(),  # MC-002 blocks
    UnknownMedicineProductionRule(),  # MC-003 blocks
    InvalidQuantityProductionRule(),  # MC-006 blocks
    ExpiryBeforeProductionRule(),  # MC-004 flags
    AlreadyExpiredAtProductionRule(),  # MC-005 flags

    # ── stock_order ──────────────────────────────────────────
    DuplicateStockOrderIdRule(),  # SO-001 blocks
    UnregisteredStockOrderRule(),  # SO-002 blocks
    UnregisteredFactoryOrderRule(),  # SO-003 blocks
    UnknownMedicineOrderRule(),  # SO-004 blocks
    InvalidQuantityStockOrderRule(),  # SO-007 blocks
    NonceReuseStockOrderRule(),  # SO-005 flags
    QuantityExceedsMaxPerStockRule(),  # SO-006 flags

    # ── factory_transfer ────────────────────────────────────
    UnregisteredSourceFactoryTransferRule(),  # FT-003 blocks
    UnregisteredTargetStockTransferRule(),  # FT-004 blocks
    UnknownSSNsInFactoryTransferRule(),  # FT-006 blocks
    CartonsNotAtSourceFactoryRule(),  # FT-007 blocks
    NoMatchingStockOrderRule(),  # FT-001 flags
    FactoryNeverProducedMedicineRule(),  # FT-002 flags
    SSNListCountMismatchRule(),  # FT-005 flags
    OvershippingFactoryRule(),  # FT-008 flags

    # ── pharmacy_order ───────────────────────────────────────
    DuplicatePharmacyOrderIdRule(),  # PO-001 blocks
    UnregisteredPharmacyOrderRule(),  # PO-002 blocks
    UnregisteredStockPharmacyOrderRule(),  # PO-003 blocks
    UnknownMedicinePharmacyOrderRule(),  # PO-004 blocks
    InvalidQuantityPharmacyOrderRule(),  # PO-006 blocks
    QuantityExceedsMaxPerPharmacyRule(),  # PO-005 flags

    # ── stock_transfer ───────────────────────────────────────
    UnregisteredSourceStockTransferRule(),  # ST-003 blocks
    UnregisteredTargetPharmacyTransferRule(),  # ST-004 blocks
    UnknownSSNsInStockTransferRule(),  # ST-006 blocks
    CartonsNotAtSourceStockRule(),  # ST-007 blocks
    NoMatchingPharmacyOrderRule(),  # ST-001 flags
    StockOvershippingRule(),  # ST-002 flags
    SSNListCountMismatchStockTransferRule(),  # ST-005 flags

    # ── prescription ─────────────────────────────────────────
    DuplicatePrescriptionIdRule(),  # RX-001 blocks
    UnregisteredPatientRule(),  # RX-002 blocks
    UnregisteredPhysicianRule(),  # RX-003 blocks
    UnknownMedicinePrescriptionRule(),  # RX-004 blocks
    PrescriptionExpiryBeforeCreationRule(),  # RX-005 flags
    PrescriptionAlreadyExpiredRule(),  # RX-006 flags
    FrequencyExceedsMaxPerPatientRule(),  # RX-007 flags
    InactivePhysicianRule(),  # RX-008 flags

    # ── dispensing ───────────────────────────────────────────
    PrescriptionNotFoundDispensingRule(),  # DE-001 blocks
    UnregisteredPharmacyDispensingRule(),  # DE-003 blocks
    UnregisteredPatientDispensingRule(),  # DE-004 blocks
    UnknownSSNsInDispensingRule(),  # DE-008 blocks
    CartonsNotAtPharmacyRule(),  # DE-009 blocks
    WrongPatientDispensingRule(),  # DE-002 flags
    WrongMedicineDispensingRule(),  # DE-005 flags
    PrescriptionAlreadyDispensedRule(),  # DE-006 flags
    FrequencyExceedsPrescribedRule(),  # DE-007 flags
]

class RuleEngine:

    def __init__(self) -> None:
        self.ALL_RULES = ALL_RULES

    def check_frauds(self, event: dict, stream_type:str, result: HandlerResult):
        for rule in self.ALL_RULES:
            if EventType.absolute(stream_type) in rule.applies_to:
                rule.evaluate(event, stream_type, result)