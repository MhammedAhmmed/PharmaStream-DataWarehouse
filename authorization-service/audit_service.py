import json


def log_event(cursor, conn, topic: str, stream_type: str, sender_id: str | None,
              event_data: dict, authorized: bool, deny_reason: str | None,
              signature_valid: bool | None):
    """
    Append an immutable audit record. Never raises — audit failure is logged
    but must not block the main authorization flow.
    """
    try:
        cursor.execute(
            """
            INSERT INTO audit_events
                (topic, stream_type, sender_id, event_data, authorized,
                 deny_reason, signature_valid)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                topic,
                stream_type,
                sender_id,
                json.dumps(event_data),
                authorized,
                deny_reason,
                signature_valid,
            )
        )
        conn.commit()
    except Exception as e:
        print(f"[AUDIT] Failed to write audit log: {e}")