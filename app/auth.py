from app.data_loader import DATA

VALID_ROLES = {"teen", "parent", "coach"}


def validate_caller(caller_id, role):
    """
    Verify that the caller exists in the collection
    associated with their claimed role.
    """

    if not isinstance(caller_id, str) or not caller_id.strip():
        return False, "invalid_request"

    if not isinstance(role, str) or role not in VALID_ROLES:
        return False, "invalid_request"

    collections = {
        "teen": ("students", "student_id"),
        "parent": ("parents", "parent_id"),
        "coach": ("coaches", "coach_id"),
    }

    collection_name, id_field = collections[role]

    caller_exists = any(
        record.get(id_field) == caller_id
        for record in DATA[collection_name]
    )

    if not caller_exists:
        return False, "forbidden"

    return True, None
