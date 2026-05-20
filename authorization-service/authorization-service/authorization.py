def entity_exists(cursor, entity_id, entity_type):

    cursor.execute(
        "SELECT 1 FROM entities WHERE entity_id=%s AND entity_type=%s",
        (entity_id, entity_type)
    )

    return cursor.fetchone() is not None

def authorize_medicine_creation(data, cursor):

    required = ["medicine_name", "factory", "serial_number", "production_date", "quantity"]  # add nonce

    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"

   
    if not entity_exists(cursor, data["factory"], "factory"):
        return False, "factory not registered"
    return True, "allowed"
def authorize_factory_transaction(data, cursor):
    required = [
        "source_factory", "target_medicine",
        "quantity", "target_stock", "order_id", "nonce"  # add nonce
    ]
    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"
    if not entity_exists(cursor, data["source_factory"], "factory"):
        return False, "source factory not registered"
    if not entity_exists(cursor, data["target_stock"], "stock"):
        return False, "target stock not registered"
    return True, "allowed"

def authorize_stock_order(data, cursor):
    required = [
        "stock", "medicine_name",
        "quantity", "order_date", "order_id", "nonce"  # add nonce
    ]
    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"
    if not entity_exists(cursor, data["stock"], "stock"):
        return False, "stock not registered"
    return True, "allowed"
# added 
# Add to authorization.py

def authorize_pharmacy_order(data, cursor):
    required = ["pharmacy", "stock", "medicine_name", "quantity", "order_date", "order_id", "nonce"]
    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"
    if not entity_exists(cursor, data["pharmacy"], "pharmacy"):
        return False, "pharmacy not registered"
    if not entity_exists(cursor, data["stock"], "stock"):
        return False, "stock not registered"
    return True, "allowed"


def authorize_stock_pharmacy_transfer(data, cursor):
    required = ["source_stock", "target_medicine", "quantity", "target_pharmacy", "order_id", "nonce"]
    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"
    if not entity_exists(cursor, data["source_stock"], "stock"):
        return False, "source stock not registered"
    if not entity_exists(cursor, data["target_pharmacy"], "pharmacy"):
        return False, "target pharmacy not registered"
    return True, "allowed"