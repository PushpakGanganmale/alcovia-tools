
import json
import re
from copy import deepcopy
from datetime import date, datetime, timedelta

from app.data_loader import DATA, ACTION_LOG
from app.auth import validate_caller
from app.permissions import authorize_student
from app.storage import save_collection, append_action, _storage_lock


class ToolError(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(message)


# Policy assumption: latest FAQ F017 supersedes F002.
MIN_RESCHEDULE_NOTICE_HOURS = 12
MAX_MONTHLY_RESCHEDULES = 3
MAX_FAQ_RESULTS = 5


# ==================================================
# VALIDATION HELPERS
# ==================================================

def parse_datetime(value):
    if not isinstance(value, str) or not value.strip():
        raise ToolError("invalid_request", "A valid datetime is required.")

    try:
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        result = datetime.fromisoformat(text)

        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError

        return result

    except (ValueError, TypeError):
        raise ToolError(
            "invalid_request",
            "Datetime must be valid ISO format and include a timezone."
        )


def get_now():
    return parse_datetime(DATA["meta"]["now"])


def parse_date(value, field_name):
    if value is None:
        return None

    if not isinstance(value, str) or not value.strip():
        raise ToolError(
            "invalid_request",
            f"{field_name} must be a valid ISO date."
        )

    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise ToolError(
            "invalid_request",
            f"Invalid {field_name} date."
        )


def require_string(args, key):
    value = args.get(key)

    if not isinstance(value, str) or not value.strip():
        raise ToolError(
            "invalid_request",
            f"'{key}' is required."
        )

    return value.strip()


def check_student_access(caller_id, role, student_id):
    allowed, error = authorize_student(
        caller_id, role, student_id
    )

    if not allowed:
        if error == "not_found":
            raise ToolError("not_found", "Student not found.")

        raise ToolError(
            "forbidden",
            "You are not authorized to access this student."
        )


def get_student(student_id):
    return next(
        (
            s for s in DATA["students"]
            if s["student_id"] == student_id
        ),
        None
    )


# ==================================================
# SAFE OUTPUT HELPERS
# ==================================================

def public_session(session):
    return {
        "session_id": session["session_id"],
        "student_id": session["student_id"],
        "type": session["type"],
        "mentor_name": session["mentor_name"],
        "start": session["start"],
        "duration_min": session["duration_min"],
        "status": session["status"],
        "summary": session.get("summary_for_family") or None,
    }


# ==================================================
# ACTION LOG HELPERS
# ==================================================

def read_action_log():
    if not ACTION_LOG.exists():
        return []

    records = []

    with ACTION_LOG.open("r", encoding="utf-8") as file:
        for line in file:
            try:
                record = json.loads(line)
                if isinstance(record, dict):
                    records.append(record)
            except (json.JSONDecodeError, TypeError):
                continue

    return records


def next_action_id(field, prefix):
    highest = 0

    for record in read_action_log():
        value = record.get(field, "")

        if isinstance(value, str) and value.startswith(prefix):
            try:
                highest = max(
                    highest,
                    int(value[len(prefix):])
                )
            except ValueError:
                continue

    return f"{prefix}{highest + 1:04d}"


# ==================================================
# TOOL 1: LIST STUDENTS
# ==================================================

def list_students(caller_id, role, args):

    if role == "teen":
        students = [
            s for s in DATA["students"]
            if s["student_id"] == caller_id
        ]

    elif role == "parent":
        parent = next(
            (
                p for p in DATA["parents"]
                if p["parent_id"] == caller_id
            ),
            None
        )

        if parent is None:
            raise ToolError("forbidden", "Parent not found.")

        linked_ids = set(parent.get("student_ids", []))

        students = [
            s for s in DATA["students"]
            if (
                s["student_id"] in linked_ids
                and caller_id in s.get("parent_ids", [])
            )
        ]

    elif role == "coach":
        coach = next(
            (
                c for c in DATA["coaches"]
                if c["coach_id"] == caller_id
            ),
            None
        )

        if coach is None:
            raise ToolError("forbidden", "Coach not found.")

        linked_ids = set(coach.get("student_ids", []))

        students = [
            s for s in DATA["students"]
            if (
                s["student_id"] in linked_ids
                and s.get("coach_id") == caller_id
            )
        ]

    else:
        raise ToolError("forbidden", "Invalid role.")

    name = args.get("name")

    if name is not None:
        if not isinstance(name, str) or not name.strip():
            raise ToolError(
                "invalid_request",
                "Name filter must be a non-empty string."
            )

        name = name.strip().casefold()

        students = [
            s for s in students
            if name in s["name"].casefold()
        ]

    return {
        "students": [
            {
                "student_id": s["student_id"],
                "name": s["name"],
                "grade": s["grade"],
                "coach_id": s["coach_id"],
                "status": s["status"],
            }
            for s in students
        ]
    }


# ==================================================
# TOOL 2: GET ROADMAP
# ==================================================

def get_roadmap(caller_id, role, args):
    student_id = require_string(args, "student_id")

    check_student_access(caller_id, role, student_id)

    roadmap = next(
        (
            r for r in DATA["roadmaps"]
            if r["student_id"] == student_id
        ),
        None
    )

    if roadmap is None:
        raise ToolError("not_found", "Roadmap not found.")

    return {"roadmap": deepcopy(roadmap)}


# ==================================================
# TOOL 3: LIST SESSIONS
# ==================================================

def list_sessions(caller_id, role, args):
    student_id = require_string(args, "student_id")

    check_student_access(caller_id, role, student_id)

    status_filter = args.get("status")

    if status_filter not in (None, "upcoming", "past"):
        raise ToolError(
            "invalid_request",
            "Status must be upcoming or past."
        )

    now = get_now()
    result = []

    for session in DATA["sessions"]:
        if session["student_id"] != student_id:
            continue

        if session["status"] == "cancelled":
            continue

        start = parse_datetime(session["start"])

        if status_filter == "upcoming":
            if session["status"] != "scheduled" or start < now:
                continue

        elif status_filter == "past":
            if start >= now:
                continue

        result.append(session)

    result.sort(key=lambda s: parse_datetime(s["start"]))

    return {
        "sessions": [
            public_session(s) for s in result
        ]
    }


# ==================================================
# TOOL 4: GET PROGRESS
# ==================================================

def get_progress(caller_id, role, args):
    student_id = require_string(args, "student_id")

    check_student_access(caller_id, role, student_id)

    start_date = parse_date(args.get("from"), "from")
    end_date = parse_date(args.get("to"), "to")

    if start_date and end_date and start_date > end_date:
        raise ToolError(
            "invalid_request",
            "'from' cannot be later than 'to'."
        )

    entries = []

    for log in DATA["progress_logs"]:
        if log["student_id"] != student_id:
            continue

        log_date = parse_date(log["date"], "log date")

        if start_date and log_date < start_date:
            continue

        if end_date and log_date > end_date:
            continue

        entries.append({
            "log_id": log["log_id"],
            "student_id": log["student_id"],
            "date": log["date"],
            "text": log["text"],
        })

    entries.sort(key=lambda x: x["date"])

    return {"entries": entries}


# ==================================================
# TOOL 5: SEARCH FAQS
# ==================================================

def normalize_words(text):
    ignored = {
        "a", "an", "the", "is", "are", "how", "what",
        "do", "does", "and", "i", "can", "to", "of",
        "for", "in", "on", "my", "me", "we", "you",
        "it", "this", "that", "please", "tell", "about"
    }

    replacements = {
        "sessions": "session",
        "mentors": "mentor",
        "students": "student",
        "rescheduling": "reschedule",
        "rescheduled": "reschedule",
        "reschedules": "reschedule",
        "missed": "miss",
        "classes": "class",
    }

    words = re.findall(r"[a-z0-9]+", text.casefold())
    result = set()

    for word in words:
        if word in ignored:
            continue

        word = replacements.get(word, word)

        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
            word = word[:-1]

        result.add(word)

    return result


def search_faqs(caller_id, role, args):
    query = require_string(args, "query")
    query_words = normalize_words(query)

    if not query_words:
        return {"results": []}

    question_matches = []
    answer_matches = []

    for faq in DATA["faqs"]:
        if faq.get("audience", "all") not in ("all", role):
            continue

        question_words = normalize_words(faq.get("question", ""))
        answer_words = normalize_words(faq.get("answer", ""))

        q_overlap = query_words & question_words
        a_overlap = query_words & answer_words

        q_score = len(q_overlap) / len(query_words)
        a_score = len(a_overlap) / len(query_words)

        if q_score >= 0.5:
            question_matches.append((q_score, faq))
        elif a_score >= 0.7:
            answer_matches.append((a_score, faq))

    matches = question_matches or answer_matches

    matches.sort(
        key=lambda item: (
            item[0],
            item[1].get("updated_at", "")
        ),
        reverse=True
    )

    return {
        "results": [
            {
                "faq_id": faq["faq_id"],
                "question": faq["question"],
                "answer": faq["answer"],
                "updated_at": faq["updated_at"],
            }
            for score, faq in matches[:MAX_FAQ_RESULTS]
        ]
    }


# ==================================================
# TOOL 6: RESCHEDULE SESSION
# ==================================================

def reschedule_session(caller_id, role, args):
    session_id = require_string(args, "session_id")
    new_text = require_string(args, "new_datetime")
    new_datetime = parse_datetime(new_text)

    with _storage_lock:
        session = next(
            (
                s for s in DATA["sessions"]
                if s["session_id"] == session_id
            ),
            None
        )

        if session is None:
            raise ToolError("not_found", "Session not found.")

        student_id = session["student_id"]

        check_student_access(caller_id, role, student_id)

        now = get_now()
        current_start = parse_datetime(session["start"])

        if session["status"] != "scheduled" or current_start <= now:
            raise ToolError(
                "invalid_request",
                "Only future scheduled sessions can be rescheduled."
            )

        if new_datetime < now + timedelta(
            hours=MIN_RESCHEDULE_NOTICE_HOURS
        ):
            raise ToolError(
                "invalid_request",
                f"At least {MIN_RESCHEDULE_NOTICE_HOURS} hours' notice is required."
            )

        if new_datetime == current_start:
            raise ToolError(
                "invalid_request",
                "New time is the same as the current time."
            )

        month = new_datetime.strftime("%Y-%m")
        count = 0

        for action in read_action_log():
            if (
                action.get("action") == "reschedule_session"
                and action.get("student_id") == student_id
            ):
                try:
                    logged_month = parse_datetime(
                        action["new_datetime"]
                    ).strftime("%Y-%m")

                    if logged_month == month:
                        count += 1

                except (KeyError, ToolError):
                    continue

        if count >= MAX_MONTHLY_RESCHEDULES:
            raise ToolError(
                "invalid_request",
                "Monthly rescheduling limit reached."
            )

        for other in DATA["sessions"]:
            if (
                other["session_id"] != session_id
                and other["student_id"] == student_id
                and other["status"] == "scheduled"
                and parse_datetime(other["start"]) == new_datetime
            ):
                raise ToolError(
                    "invalid_request",
                    "Another session already exists at this time."
                )

        old_datetime = session["start"]
        session["start"] = new_text

        try:
            save_collection("sessions")

            append_action({
                "action": "reschedule_session",
                "caller_id": caller_id,
                "role": role,
                "student_id": student_id,
                "session_id": session_id,
                "old_datetime": old_datetime,
                "new_datetime": new_text,
                "created_at": DATA["meta"]["now"],
            })

        except Exception:
            session["start"] = old_datetime

            try:
                save_collection("sessions")
            except Exception:
                pass

            raise

        return {"session": public_session(session)}


# ==================================================
# TOOL 7: ESCALATE TO COACH
# ==================================================

def escalate_to_coach(caller_id, role, args):
    student_id = require_string(args, "student_id")
    reason = require_string(args, "reason")
    summary = require_string(args, "summary")

    check_student_access(caller_id, role, student_id)

    student = get_student(student_id)

    if student is None:
        raise ToolError("not_found", "Student not found.")

    coach_id = student.get("coach_id")

    if not coach_id:
        raise ToolError(
            "invalid_request",
            "No coach is assigned."
        )

    with _storage_lock:
        task = {
            "task_id": next_action_id("task_id", "T-"),
            "student_id": student_id,
            "coach_id": coach_id,
            "reason": reason,
        }

        append_action({
            "action": "escalate_to_coach",
            **task,
            "summary": summary,
            "caller_id": caller_id,
            "role": role,
            "created_at": DATA["meta"]["now"],
        })

    return {"task": task}


# ==================================================
# TOOL 8: LOG FEEDBACK
# ==================================================

def log_feedback(caller_id, role, args):
    student_id = require_string(args, "student_id")
    feedback_text = require_string(args, "text")

    check_student_access(caller_id, role, student_id)

    with _storage_lock:
        feedback = {
            "feedback_id": next_action_id("feedback_id", "FB-"),
            "student_id": student_id,
        }

        append_action({
            "action": "log_feedback",
            **feedback,
            "text": feedback_text,
            "caller_id": caller_id,
            "role": role,
            "created_at": DATA["meta"]["now"],
        })

    return {"feedback": feedback}


# ==================================================
# TOOL REGISTRY
# ==================================================

TOOL_FUNCTIONS = {
    "list_students": list_students,
    "get_roadmap": get_roadmap,
    "list_sessions": list_sessions,
    "get_progress": get_progress,
    "search_faqs": search_faqs,
    "reschedule_session": reschedule_session,
    "escalate_to_coach": escalate_to_coach,
    "log_feedback": log_feedback,
}


# ==================================================
# CENTRAL EXECUTION
# ==================================================

def run_tool(tool_name, caller_id, role, args):

    if not isinstance(tool_name, str) or tool_name not in TOOL_FUNCTIONS:
        raise ToolError("not_found", "Unknown tool.")

    valid, error = validate_caller(caller_id, role)

    if not valid:
        if error == "invalid_request":
            raise ToolError(
                "invalid_request",
                "Invalid caller identity or role."
            )

        raise ToolError(
            "forbidden",
            "Caller could not be verified."
        )

    if not isinstance(args, dict):
        raise ToolError(
            "invalid_request",
            "'args' must be a JSON object."
        )

    return TOOL_FUNCTIONS[tool_name](
        caller_id,
        role,
        args
    )
