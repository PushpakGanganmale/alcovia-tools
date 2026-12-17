from fastapi import FastAPI, Request

from app.tools import run_tool, ToolError
from app.storage import reset_storage


app = FastAPI(
    title="Alcovia Tools API",
    description="Privacy-aware HTTP tool layer for Alcovia.",
    version="1.0.0",
)


TOOL_DEFINITIONS = [
    {
        "name": "list_students",
        "description": (
            "List students accessible to the authenticated caller. "
            "Parents see their linked students, coaches see assigned students, "
            "and teens see only themselves. Optional name filter."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Optional student name filter."}
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_roadmap",
        "description": (
            "Retrieve the roadmap and milestones for a student. "
            "Only the student, their linked parent, or assigned coach may access it."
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
            "List a student's sessions. Optional status is upcoming or past. "
            "Only family-safe session summaries are returned; internal notes are never exposed."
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
            "Retrieve progress logs for an authorized student. "
            "Optional from and to filters use inclusive YYYY-MM-DD dates."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "from": {"type": "string", "format": "date"},
                "to": {"type": "string", "format": "date"},
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_faqs",
        "description": (
            "Search FAQs relevant to the caller's role. "
            "Results are restricted by the FAQ audience field."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"}
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "reschedule_session",
        "description": (
            "Reschedule an authorized student's future scheduled session. "
            "Requires a timezone-aware ISO datetime and at least 24 hours' notice. "
            "Enforces the monthly rescheduling limit and prevents exact-time conflicts. "
            "This changes persistent session data."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
                "new_datetime": {
                    "type": "string",
                    "description": "Timezone-aware ISO datetime."
                },
            },
            "required": ["session_id", "new_datetime"],
            "additionalProperties": False,
        },
    },
    {
        "name": "escalate_to_coach",
        "description": (
            "Create an escalation task for the student's assigned coach. "
            "Requires an authorized student, a reason, and a useful summary. "
            "This records a persistent action."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "reason": {"type": "string"},
                "summary": {"type": "string"},
            },
            "required": ["student_id", "reason", "summary"],
            "additionalProperties": False,
        },
    },
    {
        "name": "log_feedback",
        "description": (
            "Record feedback from an authorized student or their linked parent. "
            "Requires the student ID and non-empty feedback text."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "string"},
                "text": {"type": "string"},
            },
            "required": ["student_id", "text"],
            "additionalProperties": False,
        },
    },
]


@app.get("/")
def health_check():
    return {
        "ok": True,
        "data": {"service": "Alcovia Tools API", "status": "running"}
    }


@app.get("/tools")
def get_tools():
    return {"tools": TOOL_DEFINITIONS}


@app.post("/tools/{tool_name}")
async def execute_tool(tool_name: str, request: Request):
    try:
        payload = await request.json()
    except Exception:
        return {
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": "Request body must contain valid JSON."
            }
        }

    if not isinstance(payload, dict):
        return {
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": "Request body must be a JSON object."
            }
        }

    caller_id = payload.get("caller_id")
    role = payload.get("role")
    args = payload.get("args")

    if not isinstance(args, dict):
        return {
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": "'args' must be a JSON object."
            }
        }

    try:
        result = run_tool(
            tool_name=tool_name,
            caller_id=caller_id,
            role=role,
            args=args,
        )

        return {"ok": True, "data": result}

    except ToolError as error:
        return {
            "ok": False,
            "error": {
                "code": error.code,
                "message": error.message,
            }
        }

    except Exception:
        # Do not expose internal exceptions or private dataset details.
        return {
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": "The request could not be completed."
            }
        }


@app.post("/reset")
def reset():
    reset_storage()
    return {
        "ok": True,
        "data": {"reset": True}
    }
