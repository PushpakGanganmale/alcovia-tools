import json
from pathlib import Path

files = [
    "students", "parents", "coaches",
    "roadmaps", "sessions", "progress_logs",
    "faqs", "meta", "sample_calls"
]

for name in files:
    path = Path("data") / f"{name}.json"
    data = json.loads(path.read_text(encoding="utf-8"))

    print(f"\n========== {name}.json ==========")

    if isinstance(data, list):
        print("TOTAL RECORDS:", len(data))
        print(json.dumps(data[:2], indent=2, ensure_ascii=False))
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False))
