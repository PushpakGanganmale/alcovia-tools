# Alcovia Tools API

A FastAPI-based tool layer for the Alcovia AI assistant. It exposes eight secure tools that allow teens, parents, and coaches to access student information and perform authorized actions.

## Features

- Eight API tools for student information, roadmaps, sessions, progress, FAQs, and actions.
- Role-based authorization for teens, parents, and coaches.
- Privacy checks to prevent unauthorized access to student data.
- Input validation and structured error responses.
- Session rescheduling with persistent changes during runtime.
- Action logging in `actions_log.jsonl`.
- Dataset reset endpoint for repeatable testing.
- Automated tests using pytest.

## Tech Stack

- Python
- FastAPI
- Uvicorn
- Pydantic
- Pytest

## Project Structure

```text
alcovia-tools/
├── app/
│   ├── main.py
│   └── ...
├── data/
│   ├── students.json
│   ├── parents.json
│   ├── coaches.json
│   ├── roadmaps.json
│   ├── sessions.json
│   ├── progress_logs.json
│   ├── faqs.json
│   └── meta.json
├── tests/
├── actions_log.jsonl
├── requirements.txt
└── README.md
```

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/PushpakGanganmale/alcovia-tools.git
cd alcovia-tools
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Start the API

```bash
uvicorn app.main:app --reload
```

The API runs at `http://127.0.0.1:8000`.

Interactive API documentation: `http://127.0.0.1:8000/docs`

## Available Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/tools` | Lists available tools and argument schemas |
| POST | `/tools/{tool_name}` | Executes an authorized tool |
| POST | `/reset` | Restores original data and clears action logs |

### Available Tools

1. `list_students`
2. `get_roadmap`
3. `list_sessions`
4. `get_progress`
5. `search_faqs`
6. `reschedule_session`
7. `escalate_to_coach`
8. `log_feedback`

## Running Tests

```bash
python -m pytest -v
```

## Data and Design Decisions

- The provided JSON files are treated as the source of truth.
- `meta.json` provides the current date and time instead of relying on the system clock.
- Access is checked using the caller's authenticated ID and role before returning student-specific information.
- Parents can access only their linked students, teens only their own records, and coaches only their assigned students.
- Missing or ambiguous information is not replaced with assumptions.
- Actions are validated before execution and recorded in `actions_log.jsonl`.
- Successful session rescheduling is reflected in subsequent session queries.
- `/reset` restores the original dataset to support repeatable testing.

## Error Handling

The API returns structured errors using these codes:

- `forbidden`
- `not_found`
- `invalid_request`
- `needs_clarification`

The service is designed to prioritize privacy, correctness, and safe execution of actions.
