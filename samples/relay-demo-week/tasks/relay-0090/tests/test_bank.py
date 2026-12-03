"""Hidden checks: the agent's journal replayed through the verifier's own copy of the world."""
import json, os, pytest
import grade

APP = os.environ.get("RELAY_APP", "/app")
R = grade.grade(APP, "scenario.json")
ITEMS = {i["id"]: i for i in R["items"]}


@pytest.mark.parametrize("item_id", sorted(ITEMS))
def test_item(item_id):
    it = ITEMS[item_id]
    assert it["passed"], f"[{it['tag']}] {it['detail']}"
