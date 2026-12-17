from app.auth import validate_caller
from app.permissions import authorize_student


def test_parent_can_access_linked_student():
    assert authorize_student("P004", "parent", "ST005") == (True, None)


def test_parent_can_access_second_linked_student():
    assert authorize_student("P004", "parent", "ST006") == (True, None)


def test_parent_cannot_access_unrelated_student():
    allowed, error = authorize_student("P001", "parent", "ST002")
    assert allowed is False
    assert error == "forbidden"


def test_teen_can_access_own_record():
    assert authorize_student("ST001", "teen", "ST001") == (True, None)


def test_teen_cannot_access_another_student():
    allowed, error = authorize_student("ST001", "teen", "ST002")
    assert allowed is False
    assert error == "forbidden"


def test_assigned_coach_can_access_student():
    assert authorize_student("C01", "coach", "ST001") == (True, None)


def test_coach_cannot_access_unassigned_student():
    allowed, error = authorize_student("C01", "coach", "ST003")
    assert allowed is False
    assert error == "forbidden"


def test_unknown_student_returns_not_found():
    allowed, error = authorize_student("P001", "parent", "ST999")
    assert allowed is False
    assert error == "not_found"


def test_invalid_caller_returns_forbidden():
    assert validate_caller("P999", "parent") == (False, "forbidden")


def test_invalid_role_is_rejected():
    assert validate_caller("P001", "admin") == (False, "invalid_request")


def test_empty_caller_id_is_rejected():
    assert validate_caller("", "parent") == (False, "invalid_request")
