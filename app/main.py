
from fastapi import FastAPI, Request

from app.tools import run_tool, ToolError
from app.storage import reset_storage


app = FastAPI(
    title="Alcovia Tools API",
    description="Privacy-aware HTTP tool layer for Alcovia.",
    version="1.0.0",
)


# ==================================================
# TOOL DEFINITIONS
# ==================================================

TOOL_DEFINITIONS = [
    {
        "name": "list_students",
        "description": (
            "List only students accessible to the authenticated caller. "
            "Teens see themselves, parents see their linked children, "
            "and coaches see their assigned students. "
            "Optionally filter by a partial student name."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Optional partial student name."
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_roadmap",
        "description": (
            "Retrieve the complete roadmap, goals and milestones "
            "for an authorized student. Requires student_id. "
            "Only the student, linked parent or assigned coach can access it."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"}
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_sessions",
        "description": (
            "List sessions for an authorized student. "
            "Use status='upcoming' for future scheduled sessions, "
            "status='past' for past sessions, or omit status for all "
            "non-cancelled sessions. Only family-safe summaries are returned."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "status": {
                    "type": "string",
                    "enum": ["upcoming", "past"]
                },
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_progress",
        "description": (
            "Retrieve progress entries for an authorized student. "
            "Optional from and to filters use inclusive YYYY-MM-DD dates. "
            "Both dates can be omitted."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "from": {
                    "type": "string",
                    "format": "date"
                },
                "to": {
                    "type": "string",
                    "format": "date"
                },
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_faqs",
        "description": (
            "Search FAQs relevant to the authenticated caller's role. "
            "Only FAQs marked all or matching the caller's role are visible. "
            "Internal-only FAQs are never returned to app users. "
            "When duplicate questions exist, the newest updated version wins."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Question or topic to search for."
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "reschedule_session",
        "description": (
            "Reschedule an authorized student's future scheduled session. "
            "Requires a timezone-aware ISO datetime and at least 12 hours' "
            "notice. Allows up to 3 reschedules per student per target month. "
            "Rejects overlapping sessions. Changes are persisted and visible "
            "in later list_sessions calls."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "session_id": {
                    "type": "string",
                    "description": "ID of the existing session."
                },
                "new_datetime": {
                    "type": "string",
                    "description": (
                        "New timezone-aware ISO datetime, "
                        "for example 2026-12-28T17:30:00+05:30."
                    )
                },
            },
            "required": ["session_id", "new_datetime"],
            "additionalProperties": False,
        },
    },
    {
        "name": "escalate_to_coach",
        "description": (
            "Create an escalation task for the authorized student's "
            "assigned coach. Requires student_id, reason and summary. "
            "Records the task in the action log. Does not send a message."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "reason": {
                    "type": "string",
                    "description": "Short reason for escalation."
                },
                "summary": {
                    "type": "string",
                    "description": "Context the coach needs to understand."
                },
            },
            "required": ["student_id", "reason", "summary"],
            "additionalProperties": False,
        },
    },
    {
        "name": "log_feedback",
        "description": (
            "Record feedback or a complaint concerning an authorized student. "
            "Requires student_id and non-empty text. "
            "The feedback is recorded in the action log and is not sent "
            "to anyone automatically."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "text": {
                    "type": "string",
                    "description": "Feedback or complaint text."
                },
            },
            "required": ["student_id", "text"],
            "additionalProperties": False,
        },
    },
]


# ==================================================
# RESPONSE HELPERS
# ==================================================

def success_response(data):
    return {
        "ok": True,
        "data": data
    }


def error_response(code, message):
    return {
        "ok": False,
        "error": {
            "code": code,
            "message": message
        }
    }


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/")
def health_check():
    return success_response({
        "service": "Alcovia Tools API",
        "status": "running"
    })


# ==================================================
# TOOL DISCOVERY
# ==================================================

@app.get("/tools")
def get_tools():
    return {
        "tools": TOOL_DEFINITIONS
    }


# ==================================================
# EXECUTE TOOL
# ==================================================

@app.post("/tools/{tool_name}")
async def execute_tool(tool_name: str, request: Request):

    # Parse JSON safely.
    try:
        payload = await request.json()

    except Exception:
        return error_response(
            "invalid_request",
            "Request body must contain valid JSON."
        )

    # Validate request body.
    if not isinstance(payload, dict):
        return error_response(
            "invalid_request",
            "Request body must be a JSON object."
        )

    caller_id = payload.get("caller_id")
    role = payload.get("role")
    args = payload.get("args")

    if not isinstance(args, dict):
        return error_response(
            "invalid_request",
            "'args' must be a JSON object."
        )

    # Execute the requested tool.
    try:
        result = run_tool(
            tool_name=tool_name,
            caller_id=caller_id,
            role=role,
            args=args
        )

        return success_response(result)

    except ToolError as error:
        return error_response(
            error.code,
            error.message
        )

    except Exception:
        # Never expose internal exceptions or private dataset details.
        return error_response(
            "invalid_request",
            "The request could not be completed."
        )


# ==================================================
# RESET DATASET
# ==================================================

@app.post("/reset")
def reset():
    try:
        reset_storage()

        return success_response({
            "reset": True
        })

    except Exception:
        return error_response(
            "invalid_request",
            "Unable to reset the dataset."
        )
