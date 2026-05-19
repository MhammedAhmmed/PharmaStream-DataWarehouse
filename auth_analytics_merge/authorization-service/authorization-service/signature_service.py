import json
import base64
import hashlib
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.exceptions import InvalidSignature


# ─── field that carries the signature in each schema ───────────────────────
SIGN_FIELD = "sign"

# ─── which field identifies the signer per topic ───────────────────────────
SIGNER_FIELD_MAP = {
    "medicine_creation.requests":     "factory",
    "factory_transaction.requests":   "source_factory",
    "stock_order.requests":           "stock",
    "pharmacy_order.requests":        "pharmacy",
    "stock_pharmacy_txn.requests":    "source_stock",
    "dispensing.requests":            "pharmacy_id",
    "prescription.requests":          "physician-info",   # nested
}


def get_signer_id(topic: str, data: dict) -> str | None:
    field = SIGNER_FIELD_MAP.get(topic)
    if not field:
        return None
    if field == "physician-info":
        # prescription schema nests physician SSN
        return data.get("physician-info", {}).get("ssn")
    return data.get(field)


def get_public_key_pem(cursor, entity_id: str) -> str | None:
    cursor.execute(
        "SELECT public_key FROM entities WHERE entity_id = %s",
        (entity_id,)
    )
    row = cursor.fetchone()
    return row[0] if row else None


def canonical_payload(data: dict) -> bytes:
    payload = {k: v for k, v in data.items() if k != SIGN_FIELD}
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def verify_signature(cursor, topic: str, data: dict) -> tuple[bool, str]:
    """
    Returns (is_valid, reason).
    Expects data['sign'] to be a base64-encoded RSA-PSS signature
    over SHA-256 of the canonical JSON payload.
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

    try:
        public_key = serialization.load_pem_public_key(pem.encode())
    except Exception as e:
        return False, f"malformed public key: {e}"

    try:
        signature = base64.b64decode(signature_b64)
    except Exception:
        return False, "signature is not valid base64"

    payload = canonical_payload(data)

    try:
        public_key.verify(
            signature,
            payload,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH,
            ),
            hashes.SHA256(),
        )
        return True, "signature valid"
    except InvalidSignature:
        return False, "signature verification failed"
    except Exception as e:
        return False, f"verification error: {e}"
    


# import json
# import base64
# from cryptography.hazmat.primitives import hashes, serialization
# from cryptography.hazmat.primitives.asymmetric import padding
# from cryptography.exceptions import InvalidSignature


# SIGN_FIELD = "sign"


# # ─────────────────────────────────────────────
# # 1. Public Key Loader (can be cached later)
# # ─────────────────────────────────────────────
# def get_public_key_pem(cursor, entity_id: str):
#     cursor.execute(
#         "SELECT public_key FROM entities WHERE entity_id = %s",
#         (entity_id,)
#     )
#     row = cursor.fetchone()
#     return row[0] if row else None


# # ─────────────────────────────────────────────
# # 2. Canonical Payload Builder (IMPORTANT)
# # ─────────────────────────────────────────────
# def canonical_payload(data: dict) -> bytes:
#     """
#     Standard deterministic serialization.
#     Removes signature only.
#     """
#     payload = {k: data[k] for k in data if k != SIGN_FIELD}
#     return json.dumps(
#         payload,
#         sort_keys=True,
#         separators=(",", ":")
#     ).encode("utf-8")


# # ─────────────────────────────────────────────
# # 3. Unified Signer Extraction (NO TOPIC LOGIC)
# # ─────────────────────────────────────────────
# def get_signer_id(data: dict) -> str | None:
#     """
#     All messages MUST contain actor_id.
#     """
#     return data.get("actor_id")


# # ─────────────────────────────────────────────
# # 4. Signature Verification Core
# # ─────────────────────────────────────────────
# def verify_signature(cursor, data: dict) -> tuple[bool, str]:

#     signature_b64 = data.get(SIGN_FIELD)
#     if not signature_b64:
#         return False, "missing signature"

#     signer_id = get_signer_id(data)
#     if not signer_id:
#         return False, "missing actor_id"

#     pem = get_public_key_pem(cursor, signer_id)
#     if not pem:
#         return False, f"unknown entity: {signer_id}"

#     try:
#         public_key = serialization.load_pem_public_key(pem.encode())
#     except Exception as e:
#         return False, f"invalid public key: {e}"

#     try:
#         signature = base64.b64decode(signature_b64)
#     except Exception:
#         return False, "invalid base64 signature"

#     payload = canonical_payload(data)

#     try:
#         public_key.verify(
#             signature,
#             payload,
#             padding.PSS(
#                 mgf=padding.MGF1(hashes.SHA256()),
#                 salt_length=32
#             ),
#             hashes.SHA256()
#         )
#         return True, "valid signature"

#     except InvalidSignature:
#         return False, "invalid signature"
#     except Exception as e:
#         return False, f"verification error: {e}"