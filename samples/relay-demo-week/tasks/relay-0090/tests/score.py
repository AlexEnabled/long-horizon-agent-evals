import json, os
import grade
r = grade.grade(os.environ.get("RELAY_APP", "/app"), "scenario.json")
json.dump({k: v for k, v in r.items() if k != "items"}, open("/logs/verifier/grade.json", "w"), indent=1)
print(r["score"])
