# import json
# import base64
# import hashlib
# from cryptography.hazmat.primitives import hashes, serialization
# from cryptography.hazmat.primitives.asymmetric import padding
# from cryptography.exceptions import InvalidSignature


# # ─── field that carries the signature in each schema ───────────────────────
# SIGN_FIELD = "sign"

# # ─── which field identifies the signer per topic ───────────────────────────
# SIGNER_FIELD_MAP = {
#     "medicine_creation.requests":     "factory",
#     "factory_transaction.requests":   "source_factory",
#     "stock_order.requests":           "stock",
#     "pharmacy_order.requests":        "pharmacy",
#     "stock_pharmacy_txn.requests":    "source_stock",
#     "dispensing.requests":            "pharmacy_id",
#     "prescription.requests":          "physician-info",   # nested
# }


# def get_signer_id(topic: str, data: dict) -> str | None:
#     field = SIGNER_FIELD_MAP.get(topic)
#     if not field:
#         return None
#     if field == "physician-info":
#         # prescription schema nests physician SSN
#         return data.get("physician-info", {}).get("ssn")
#     return data.get(field)


# def get_public_key_pem(cursor, entity_id: str) -> str | None:
#     cursor.execute(
#         "SELECT public_key FROM entities WHERE entity_id = %s",
#         (entity_id,)
#     )
#     row = cursor.fetchone()
#     return row[0] if row else None


# def canonical_payload(data: dict) -> bytes:
#     payload = {k: v for k, v in data.items() if k != SIGN_FIELD}
#     # print("CANONICAL PAYLOAD:", payload)
#     return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


# def verify_signature(cursor, topic: str, data: dict) -> tuple[bool, str]:
#     """
#     Returns (is_valid, reason).
#     Expects data['sign'] to be a base64-encoded RSA-PSS signature
#     over SHA-256 of the canonical JSON payload.
#     """
#     signature_b64 = data.get(SIGN_FIELD)
#     if not signature_b64:
#         return False, "missing signature field"

#     signer_id = get_signer_id(topic, data)
#     if not signer_id:
#         return False, "cannot determine signer identity"

#     pem = get_public_key_pem(cursor, signer_id)
#     if not pem:
#         return False, f"no public key registered for {signer_id}"

#     try:
#         public_key = serialization.load_pem_public_key(pem.encode())
#     except Exception as e:
#         return False, f"malformed public key: {e}"

#     try:
#         signature = base64.b64decode(signature_b64)
#     except Exception:
#         return False, "signature is not valid base64"

#     payload = canonical_payload(data)
#     print("VERIFIER PAYLOAD:", canonical_payload(data).decode('utf-8'))

#     try:
#         public_key.verify(
#             signature,
#             payload,
#             padding.PSS(
#                 mgf=padding.MGF1(hashes.SHA256()),
#                 # salt_length=padding.PSS.MAX_LENGTH,
#                 salt_length=32
#             ),
#             hashes.SHA256(),
#         )
#         return True, "signature valid"
#     except InvalidSignature:
#         return False, "signature verification failed"
#     except Exception as e:
#         return False, f"verification error: {e}"
    


# # import json
# # import base64
# # from cryptography.hazmat.primitives import hashes, serialization
# # from cryptography.hazmat.primitives.asymmetric import padding
# # from cryptography.exceptions import InvalidSignature


# # SIGN_FIELD = "sign"


# # # ─────────────────────────────────────────────
# # # 1. Public Key Loader (can be cached later)
# # # ─────────────────────────────────────────────
# # def get_public_key_pem(cursor, entity_id: str):
# #     cursor.execute(
# #         "SELECT public_key FROM entities WHERE entity_id = %s",
# #         (entity_id,)
# #     )
# #     row = cursor.fetchone()
# #     return row[0] if row else None


# # # ─────────────────────────────────────────────
# # # 2. Canonical Payload Builder (IMPORTANT)
# # # ─────────────────────────────────────────────
# # def canonical_payload(data: dict) -> bytes:
# #     """
# #     Standard deterministic serialization.
# #     Removes signature only.
# #     """
# #     payload = {k: data[k] for k in data if k != SIGN_FIELD}
# #     return json.dumps(
# #         payload,
# #         sort_keys=True,
# #         separators=(",", ":")
# #     ).encode("utf-8")


# # # ─────────────────────────────────────────────
# # # 3. Unified Signer Extraction (NO TOPIC LOGIC)
# # # ─────────────────────────────────────────────
# # def get_signer_id(data: dict) -> str | None:
# #     """
# #     All messages MUST contain actor_id.
# #     """
# #     return data.get("actor_id")


# # # ─────────────────────────────────────────────
# # # 4. Signature Verification Core
# # # ─────────────────────────────────────────────
# # def verify_signature(cursor, data: dict) -> tuple[bool, str]:

# #     signature_b64 = data.get(SIGN_FIELD)
# #     if not signature_b64:
# #         return False, "missing signature"

# #     signer_id = get_signer_id(data)
# #     if not signer_id:
# #         return False, "missing actor_id"

# #     pem = get_public_key_pem(cursor, signer_id)
# #     if not pem:
# #         return False, f"unknown entity: {signer_id}"

# #     try:
# #         public_key = serialization.load_pem_public_key(pem.encode())
# #     except Exception as e:
# #         return False, f"invalid public key: {e}"

# #     try:
# #         signature = base64.b64decode(signature_b64)
# #     except Exception:
# #         return False, "invalid base64 signature"

# #     payload = canonical_payload(data)

# #     try:
# #         public_key.verify(
# #             signature,
# #             payload,
# #             padding.PSS(
# #                 mgf=padding.MGF1(hashes.SHA256()),
# #                 salt_length=32
# #             ),
# #             hashes.SHA256()
# #         )
# #         return True, "valid signature"

# #     except InvalidSignature:
# #         return False, "invalid signature"
# #     except Exception as e:
# #         return False, f"verification error: {e}"


import json
import base64
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.exceptions import InvalidSignature

# ─── 1. Define allowed fields for each topic (Strict Allowlist) ──────────────
TOPIC_FIELDS_MAP = {
    "medicine_production": [
        "medicine_name", "factory", "serial_number", "production_date", "expiry_date","quantity"
    ],
    "stock_orders": [
        "stock", "nonce", "factory", "medicine_name", "quantity", "order_date", "order_id"
    ],
    "factory_transfers": [
        "source_factory", "target_medicine", "quantity", "ssn_list", "target_stock", "order_id", "date"
    ],
    "pharmacy_orders": [
        "pharmacy", "nonce", "stock", "medicine_name", "quantity", "order_date", "order_id"
    ],
    "stock_transfers": [
        "source_stock", "target_medicine", "quantity", "ssn_list", "target_pharmacy", "order_id", "date"
    ],
    "patient-prescription-generation": [
        "prescription_id", "creation_date", "expiry_date", "prescription_status", 
        "patient_info", "drug_info", "physician_info"
    ],
    "patient-prescription-dispensing": [
        "pharmacy_id", "pharmacy_name", "prescription_id", "patient_ssn", 
        "medicine", "signed_date", "frequency", "ssn_list", "prescription_status"
    ]
}

# ─── 2. Map the signer identity field for each topic ─────────────────────────
SIGNER_FIELD_MAP = {
    "medicine_production":             "factory",
    "stock_orders":                    "stock",
    "factory_transfers":               "source_factory",
    "pharmacy_orders":                 "pharmacy",
    "stock_transfers":                 "source_stock",
    "patient-prescription-generation": "physician_info", # Nested dictionary
    "patient-prescription-dispensing": "pharmacy_id",
}

SIGN_FIELD = "sign"


def get_signer_id(topic: str, data: dict) -> str | None:
    field = SIGNER_FIELD_MAP.get(topic)
    if not field:
        return None
    
    # Handle the nested physician_info dictionary
    if field == "physician_info":
        return data.get("physician_info", {}).get("ssn")
        
    return data.get(field)


def get_public_key_pem(cursor, entity_id: str) -> str | None:
    cursor.execute(
        "SELECT public_key FROM entities WHERE entity_id = %s",
        (entity_id,)
    )
    row = cursor.fetchone()
    return row[0] if row else None


def canonical_payload(topic: str, data: dict) -> bytes:
    """
    Constructs the payload using ONLY the allowed fields for the specific topic.
    This guarantees Kafka-injected fields are ignored.
    """
    allowed_fields = TOPIC_FIELDS_MAP.get(topic)
    if not allowed_fields:
        raise ValueError(f"No schema defined for topic: {topic}")
    
    # Extract only the explicitly permitted keys that actually exist in the payload
    payload = {k: data[k] for k in allowed_fields if k in data}
    
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode('utf-8')


def verify_signature(cursor, topic: str, data: dict) -> tuple[bool, str]:
    """
    Returns (is_valid, reason).
    """
    signature_b64 = data.get(SIGN_FIELD)
    if not signature_b64:
        return False, "missing signature field"

    signer_id = get_signer_id(topic, data)
    if not signer_id:
        return False, "cannot determine signer identity"

    pem = get_public_key_pem(cursor, signer_id)
    if not pem:
        return False, f"no public key registered for {signer_id}"

    # Clean the PEM string to ensure proper loading
    if pem.startswith("b'") or pem.startswith('b"'):
        pem = pem[2:-1]
    pem = pem.replace("\\n", "\n")

    try:
        public_key = serialization.load_pem_public_key(pem.encode('utf-8'))
    except Exception as e:
        return False, f"malformed public key: {e}"

    try:
        signature = base64.b64decode(signature_b64)
    except Exception:
        return False, "signature is not valid base64"

    # Construct the strictly filtered payload
    try:
        payload_bytes = canonical_payload(topic, data)
    except ValueError as e:
        return False, str(e)

    # For debugging: uncomment to see exactly what bytes are being verified
    print("VERIFIER PAYLOAD:", payload_bytes.decode('utf-8'))

    try:
        public_key.verify(
            signature,
            payload_bytes,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=32
            ),
            hashes.SHA256(),
        )
        return True, "signature valid"
    except InvalidSignature:
        return False, "signature verification failed"
    except Exception as e:
        return False, f"verification error: {e}"