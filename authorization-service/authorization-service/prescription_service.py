from datetime import date, datetime

# ── Authorize prescription creation (physician → system) ───────────────────

def authorize_prescription(data: dict, cursor) -> tuple[bool, str]:
    required = ["prescription_id", "creation_date", "expiry_date",
                "patient_info", "drug_info", "physician_info"]
    for field in required:
        if field not in data or not data[field]:
            return False, f"{field} missing"

    patient = data.get("patient_info", {})
    if not patient.get("ssn") or not patient.get("name"):
        return False, "patient SSN or name missing"

    physician = data.get("physician_info", {})
    if not physician.get("ssn") or not physician.get("name"):
        return False, "physician SSN or name missing"

    drug = data.get("drug_info", {})
    if not drug.get("name"):
        return False, "drug name missing"
    return True, "allowed"


# ── Authorize dispensing (pharmacy dispenses to patient) ────────────────────

def authorize_dispensing(data: dict, cursor) -> tuple[bool, str]:
    required = ["pharmacy_id", "pharmacy_name", "pharmacist_id",
                "pharmacist_name", "prescription_id", "patient_ssn",
                "medicine", "prescription_status"]
    for field in required:
        if field not in data or not data[field]:
            return False, f"{field} missing"
    cursor.execute(
        "SELECT 1 FROM entities WHERE entity_id = %s AND entity_type = 'pharmacy'",
        (data["pharmacy_id"],)
    )
    if not cursor.fetchone():
        return False, "pharmacy not registered"
    return True, "allowed"