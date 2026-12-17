import json
from pathlib import Path

data = json.loads(
    Path("data/sample_calls.json").read_text(encoding="utf-8")
)

for item in data:
    print("\n" + "=" * 60)
    print("TOOL:", item["tool"])
    print("REQUEST:")
    print(json.dumps(item["request"], indent=2))
    print("EXPECTED RESPONSE:")
    print(json.dumps(item["response"], indent=2))
