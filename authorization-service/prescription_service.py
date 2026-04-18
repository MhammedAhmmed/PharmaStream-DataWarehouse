from datetime import date, datetime


def parse_date(value) -> date | None:
    if isinstance(value, date):
        return value
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(str(value), fmt).date()
        except ValueError:
            continue
    return None


def physician_exists(cursor, ssn: str) -> bool:
    cursor.execute(
        "SELECT 1 FROM entities WHERE entity_id = %s AND entity_type = 'physician'",
        (ssn,)
    )
    return cursor.fetchone() is not None


def prescription_exists(cursor, prescription_id: str) -> bool:
    cursor.execute(
        "SELECT 1 FROM prescriptions WHERE prescription_id = %s",
        (prescription_id,)
    )
    return cursor.fetchone() is not None


def prescription_is_active(cursor, prescription_id: str) -> tuple[bool, str]:
    cursor.execute(
        "SELECT status, expiry_date FROM prescriptions WHERE prescription_id = %s",
        (prescription_id,)
    )
    row = cursor.fetchone()
    if not row:
        return False, "prescription not found"
    status, expiry_date = row
    if status != "active":
        return False, f"prescription status is '{status}'"
    if expiry_date < date.today():
        return False, "prescription has expired"
    return True, "ok"


def already_dispensed(cursor, prescription_id: str) -> bool:
    cursor.execute(
        "SELECT 1 FROM dispensing_log WHERE prescription_id = %s",
        (prescription_id,)
    )
    return cursor.fetchone() is not None


# ── Authorize prescription creation (physician → system) ───────────────────

def authorize_prescription(data: dict, cursor) -> tuple[bool, str]:
    required = ["prescription_id", "creation-date", "expiry-date",
                "patient-info", "drug-info", "physician-info"]
    for field in required:
        if field not in data or not data[field]:
            return False, f"{field} missing"

    patient = data.get("patient-info", {})
    if not patient.get("ssn") or not patient.get("name"):
        return False, "patient SSN or name missing"

    physician = data.get("physician-info", {})
    if not physician.get("ssn") or not physician.get("name"):
        return False, "physician SSN or name missing"

    drug = data.get("drug-info", {})
    if not drug.get("name"):
        return False, "drug name missing"

    if not physician_exists(cursor, physician["ssn"]):
        return False, "physician not registered"

    creation = parse_date(data.get("creation-date"))
    expiry   = parse_date(data.get("expiry-date"))
    if not creation or not expiry:
        return False, "invalid date format"
    if expiry <= creation:
        return False, "expiry date must be after creation date"
    if expiry < date.today():
        return False, "prescription already expired at creation"

    if prescription_exists(cursor, data["prescription_id"]):
        return False, "prescription ID already exists"

    return True, "allowed"


# ── Authorize dispensing (pharmacy dispenses to patient) ────────────────────

def authorize_dispensing(data: dict, cursor) -> tuple[bool, str]:
    required = ["pharmacy_id", "pharmacy_name", "pharmacist_id",
                "pharmacist_name", "prescription_id", "patient_ssn",
                "medicine", "prescription_status"]
    for field in required:
        if field not in data or not data[field]:
            return False, f"{field} missing"

    # Pharmacy must be registered
    cursor.execute(
        "SELECT 1 FROM entities WHERE entity_id = %s AND entity_type = 'pharmacy'",
        (data["pharmacy_id"],)
    )
    if not cursor.fetchone():
        return False, "pharmacy not registered"

    active, reason = prescription_is_active(cursor, data["prescription_id"])
    if not active:
        return False, reason

    if already_dispensed(cursor, data["prescription_id"]):
        return False, "prescription already dispensed"

    return True, "allowed"