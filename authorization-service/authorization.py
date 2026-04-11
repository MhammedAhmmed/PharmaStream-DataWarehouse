def entity_exists(cursor, entity_id, entity_type):

    cursor.execute(
        "SELECT 1 FROM entities WHERE entity_id=%s AND entity_type=%s",
        (entity_id, entity_type)
    )

    return cursor.fetchone() is not None
def serial_exists(cursor, serial):

    cursor.execute(
        "SELECT 1 FROM medicine_creation_events WHERE serial_number=%s",
        (serial,)
    )

    return cursor.fetchone() is not None
def order_exists(cursor, order_id):

    cursor.execute(
        "SELECT 1 FROM factory_transactions WHERE order_id=%s",
        (order_id,)
    )

    return cursor.fetchone() is not None
def authorize_medicine_creation(data, cursor):

    required = ["medicine_name", "factory", "serial_number", "production_date"]

    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"

   
    if not entity_exists(cursor, data["factory"], "factory"):
        return False, "factory not registered"

    if serial_exists(cursor, data["serial_number"]):
        return False, "serial number already exists"

    if len(data["medicine_name"]) < 2:
        return False, "invalid medicine name"

    return True, "allowed"
def authorize_factory_transaction(data, cursor):

    required = [
        "source_factory",
        "target_medicine",
        "quantity",
        "target_stock",
        "order_id"
    ]

    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"

    if not entity_exists(cursor, data["source_factory"], "factory"):
        return False, "source factory not registered"

    if not entity_exists(cursor, data["target_stock"], "stock"):
        return False, "target stock not registered"

    if data["quantity"] <= 0:
        return False, "invalid quantity"

    if order_exists(cursor, data["order_id"]):
        return False, "order id already used"

    return True, "allowed"
def authorize_stock_order(data, cursor):

    required = [
        "stock",
        "medicine_name",
        "quantity",
        "order_date",
        "order_id"
    ]

    for field in required:
        if field not in data or data[field] in [None, ""]:
            return False, f"{field} missing"

    if not entity_exists(cursor, data["stock"], "stock"):
        return False, "stock not registered"

    if data["quantity"] <= 0:
        return False, "invalid order quantity"

    if order_exists(cursor, data["order_id"]):
        return False, "order id already used"

    if len(data["medicine_name"]) < 2:
        return False, "invalid medicine name"

    return True, "allowed"