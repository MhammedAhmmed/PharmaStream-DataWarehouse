import re


# ─── which field carries the nonce per topic ───────────────────────────────
NONCE_FIELD_MAP = NONCE_FIELD_MAP = {
    "medicine_creation.requests":     ("factory",        "nonce"),
    "factory_transaction.requests":   ("source_factory", "nonce"),
    "stock_order.requests":           ("stock",          "nonce"),
    "pharmacy_order.requests":        ("pharmacy",       "nonce"),
    "stock_pharmacy_txn.requests":    ("source_stock",   "nonce"),
    "dispensing.requests":            ("pharmacy_id",    "nonce"),
    "prescription.requests":          ("physician-info", "nonce"),
}

NONCE_MIN_LENGTH = 16
NONCE_MAX_AGE_DAYS = 30          # nonces older than this are cleaned up


def validate_nonce_format(nonce: str) -> tuple[bool, str]:
    if not nonce or len(nonce) < NONCE_MIN_LENGTH:
        return False, f"nonce too short (min {NONCE_MIN_LENGTH} chars)"
    # allow hex, UUID, or alphanumeric strings
    if not re.match(r'^[a-zA-Z0-9\-_]+$', nonce):
        return False, "nonce contains invalid characters"
    return True, "ok"


def check_and_register_nonce(cursor, conn, topic: str, data: dict) -> tuple[bool, str]:
    """
    1. Extract sender_id and nonce from message.
    2. Validate nonce format.
    3. Check for replay — reject if (sender_id, nonce) already seen.
    4. Register nonce to prevent future replays.
    Returns (allowed, reason).
    """
    mapping = NONCE_FIELD_MAP.get(topic)
    if not mapping:
        return True, "no nonce check configured for this topic"

    sender_field, nonce_field = mapping

    nonce = data.get(nonce_field)
    if not nonce:
        return False, f"missing {nonce_field} (used as nonce)"

    # sender_id = data.get(sender_field, "global") if sender_field else "global"

    if sender_field == "physician-info":
        sender_id = data.get("physician-info", {}).get("ssn", "global")
    elif sender_field:
        sender_id = data.get(sender_field, "global")
    else:
        sender_id = "global"

    ok, reason = validate_nonce_format(str(nonce))
    if not ok:
        return False, reason

    # Check for replay
    cursor.execute(
    "SELECT 1 FROM nonces WHERE entity_id = %s AND nonce = %s",
    (str(sender_id), str(nonce))
)
    if cursor.fetchone():
        return False, f"replay detected: nonce '{nonce}' already used by {sender_id}"

    # Register nonce
    cursor.execute(
    "INSERT INTO nonces (entity_id, nonce, topic) VALUES (%s, %s, %s)",
    (str(sender_id), str(nonce), topic)
)
    conn.commit()
    return True, "nonce accepted"