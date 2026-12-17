
import json
import shutil
from copy import deepcopy
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SNAPSHOT_DIR = BASE_DIR / ".original_data"
ACTION_LOG = BASE_DIR / "actions_log.jsonl"

JSON_FILES = [
    "students",
    "parents",
    "coaches",
    "roadmaps",
    "sessions",
    "progress_logs",
    "faqs",
    "meta",
]


def read_json(path: Path):
    """Read JSON data from the given file path."""
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def write_json(path: Path, data):
    """Write JSON data to the given file path."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


def create_original_snapshots():
    """
    Create original dataset snapshots only once.
    These files remain unchanged when application data is updated.
    """
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    for name in JSON_FILES:
        source_path = DATA_DIR / f"{name}.json"
        snapshot_path = SNAPSHOT_DIR / f"{name}.json"

        if not source_path.exists():
            raise FileNotFoundError(
                f"Required dataset file not found: {source_path}"
            )

        if not snapshot_path.exists():
            shutil.copy2(source_path, snapshot_path)


def load_original_data():
    """Load the untouched original dataset."""
    return {
        name: read_json(SNAPSHOT_DIR / f"{name}.json")
        for name in JSON_FILES
    }


def load_data():
    """Load the current application dataset."""
    return {
        name: read_json(DATA_DIR / f"{name}.json")
        for name in JSON_FILES
    }


# Create snapshots before loading application data.
create_original_snapshots()

# Keep an untouched copy for POST /reset.
ORIGINAL_DATA = deepcopy(load_original_data())

# Load current data, including previously saved changes.
DATA = load_data()


def reset_data():
    """
    Restore all datasets to their original state.
    Keep the DATA dictionary object unchanged so imported references
    in other modules remain valid.
    """
    DATA.clear()
    DATA.update(deepcopy(ORIGINAL_DATA))

    for name in JSON_FILES:
        write_json(DATA_DIR / f"{name}.json", DATA[name])

    ACTION_LOG.parent.mkdir(parents=True, exist_ok=True)
    ACTION_LOG.write_text("", encoding="utf-8")

    return DATA


def save_collection(name):
    """Save one updated collection to its JSON file."""
    if name not in JSON_FILES:
        raise ValueError(f"Unknown data collection: {name}")

    write_json(DATA_DIR / f"{name}.json", DATA[name])


def append_action(action):
    """Append an action record to the JSONL action log."""
    ACTION_LOG.parent.mkdir(parents=True, exist_ok=True)

    with ACTION_LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps(action, ensure_ascii=False) + "\n")
