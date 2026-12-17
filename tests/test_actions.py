import pytest
from copy import deepcopy

from app import tools


@pytest.fixture
def isolated_data(monkeypatch):
    original = deepcopy(tools.DATA)
    actions = []

    monkeypatch.setattr(tools, "save_collection", lambda name: None)
    monkeypatch.setattr(tools, "append_action", lambda action: actions.append(action))
    monkeypatch.setattr(tools, "read_action_log", lambda: actions.copy())

    yield actions

    tools.DATA.clear()
    tools.DATA.update(original)


def test_reschedule_session_success(isolated_data):
    result = tools.run_tool(
        "reschedule_session",
        "P014",
        "parent",
        {
            "session_id": "S005",
            "new_datetime": "2026-12-30T17:30:00+05:30",
        },
    )

    assert result["session"]["session_id"] == "S005"
    assert result["session"]["start"] == "2026-12-30T17:30:00+05:30"
    assert len(isolated_data) == 1
    assert isolated_data[0]["action"] == "reschedule_session"


def test_reschedule_rejects_past_or_insufficient_notice(isolated_data):
    with pytest.raises(tools.ToolError) as exc:
        tools.run_tool(
            "reschedule_session",
            "P014",
            "parent",
            {
                "session_id": "S005",
                "new_datetime": "2026-12-21T11:00:00+05:30",
            },
        )

    assert exc.value.code == "invalid_request"
    assert isolated_data == []


def test_reschedule_rejects_unauthorized_parent(isolated_data):
    with pytest.raises(tools.ToolError) as exc:
        tools.run_tool(
            "reschedule_session",
            "P001",
            "parent",
            {
                "session_id": "S005",
                "new_datetime": "2026-12-30T17:30:00+05:30",
            },
        )

    assert exc.value.code == "forbidden"
    assert isolated_data == []


def test_reschedule_rejects_session_time_conflict(isolated_data):
    with pytest.raises(tools.ToolError) as exc:
        tools.run_tool(
            "reschedule_session",
            "P014",
            "parent",
            {
                "session_id": "S005",
                "new_datetime": "2026-12-26T18:00:00+05:30",
            },
        )

    assert exc.value.code == "invalid_request"
    assert isolated_data == []


def test_escalate_to_coach_success(isolated_data):
    result = tools.run_tool(
        "escalate_to_coach",
        "P009",
        "parent",
        {
            "student_id": "ST009",
            "reason": "mentor_change",
            "summary": "Parent requested a mentor change.",
        },
    )

    assert result["task"] == {
        "task_id": "T-0001",
        "student_id": "ST009",
        "coach_id": "C02",
        "reason": "mentor_change",
    }
    assert isolated_data[0]["action"] == "escalate_to_coach"


def test_escalate_rejects_unauthorized_parent(isolated_data):
    with pytest.raises(tools.ToolError) as exc:
        tools.run_tool(
            "escalate_to_coach",
            "P001",
            "parent",
            {
                "student_id": "ST009",
                "reason": "mentor_change",
                "summary": "Unauthorized request.",
            },
        )

    assert exc.value.code == "forbidden"
    assert isolated_data == []


def test_log_feedback_success(isolated_data):
    result = tools.run_tool(
        "log_feedback",
        "ST010",
        "teen",
        {
            "student_id": "ST010",
            "text": "The last workshop was too fast.",
        },
    )

    assert result["feedback"] == {
        "feedback_id": "FB-0001",
        "student_id": "ST010",
    }
    assert isolated_data[0]["action"] == "log_feedback"


def test_log_feedback_rejects_another_student(isolated_data):
    with pytest.raises(tools.ToolError) as exc:
        tools.run_tool(
            "log_feedback",
            "ST010",
            "teen",
            {
                "student_id": "ST009",
                "text": "Unauthorized feedback.",
            },
        )

    assert exc.value.code == "forbidden"
    assert isolated_data == []
