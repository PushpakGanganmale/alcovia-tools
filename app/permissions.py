from app.data_loader import DATA


def get_student(student_id):
    return next(
        (
            student for student in DATA["students"]
            if student["student_id"] == student_id
        ),
        None
    )


def authorize_student(caller_id, role, student_id):
    student = get_student(student_id)

    if not student:
        return False, "not_found"

    if role == "teen":
        if caller_id == student_id:
            return True, None

    elif role == "parent":
        parent = next(
            (
                p for p in DATA["parents"]
                if p["parent_id"] == caller_id
            ),
            None
        )

        if parent and student_id in parent["student_ids"] and caller_id in student["parent_ids"]:
            return True, None

    elif role == "coach":
        coach = next(
            (
                c for c in DATA["coaches"]
                if c["coach_id"] == caller_id
            ),
            None
        )

        if coach and student_id in coach["student_ids"] and student["coach_id"] == caller_id:
            return True, None

    return False, "forbidden"
