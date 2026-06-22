from enum import Enum


# ─── Kafka Topics ────────────────────────────────────────────────────────────

class KafkaTopic(str, Enum):
    FACTORY_RESULTS   = "factory_transaction.results"
    MEDICINE_RESULTS  = "stock_pharmacy_txn.results"  ## insure from consume on the correcttopics
    DEAD_LETTER       = "authorization.dead_letter"


ALL_TOPICS: list[str] = [t.value for t in KafkaTopic]


class StreamKey(str, Enum):
    FACTORIES         = "factories_stream"
    MEDICINES         = "medicines_stream"
    REJECTIONS        = "rejections_stream"
    INVALID_SIGNATURE = "invalid_signature_stream"
    PHARMACIES        = "pharmacies_stream"
