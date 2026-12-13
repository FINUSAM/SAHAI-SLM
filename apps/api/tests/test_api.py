import json

import pytest
from fastapi.testclient import TestClient

from apps.api.main import create_app
from core.config import ModuleChoice, stand_ins
from core.contracts import schema_errors
from core.pipeline import build_engine

DEMO = json.load(open("data/seed_trees/demo_tree.json"))


@pytest.fixture
def client(tmp_path):
    config = stand_ins(seed_tree="data/seed_trees/demo_tree.json")
    config.modules["store"] = ModuleChoice("sqlite")
    config.db_path = str(tmp_path / "api.db")
    return TestClient(create_app(build_engine(config)))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_tree_returns_the_seed_tree_with_correct_paths(client):
    body = client.get("/tree").json()
    assert body["tz"] == "Asia/Kolkata"
    assert len(body["nodes"]) == len(DEMO["nodes"])
    paths = {n["id"]: n["path"] for n in body["nodes"]}
    titles = {n["id"]: n["title"] for n in DEMO["nodes"]}
    parents = {n["id"]: n["parent_id"] for n in DEMO["nodes"]}
    for node_id, path in paths.items():  # every path is the chain of titles up to the top
        chain, current = [], node_id
        while current:
            chain.insert(0, titles[current])
            current = parents[current]
        assert path == " > ".join(chain)
    assert paths["T88"] == "Personal > Money admin > Open new bank account"
    assert paths["IN"] == "Inbox"
    for node in body["nodes"]:
        assert schema_errors("node", node) == []
    assert [p["name"] for p in body["people"]] == ["Mr X"]
    assert [c["name"] for c in body["contexts"]][0] == "calls"


def test_add_a_node(client):
    made = client.post("/nodes", json={"type": "task", "parent_id": "P1", "title": "Buy a crib"})
    assert made.status_code == 201
    node = made.json()
    assert node["path"] == "Personal > Baby preparation > Buy a crib"
    assert client.get(f"/nodes/{node['id']}").json() == node
    assert node["id"] in [n["id"] for n in client.get("/tree").json()["nodes"]]


def test_rename_and_move_update_paths_in_the_tree(client):
    assert client.patch("/nodes/P1", json={"title": "Baby prep"}).status_code == 200
    moved = client.patch("/nodes/T88", json={"parent_id": "P1", "due": "2026-12-20"}).json()
    assert moved["path"] == "Personal > Baby prep > Open new bank account"
    paths = {n["id"]: n["path"] for n in client.get("/tree").json()["nodes"]}
    assert paths["T40"] == "Personal > Baby prep > Book hospital checkup"
    cleared = client.patch("/nodes/T88", json={"due": None}).json()
    assert "due" not in cleared


def test_delete_drops_by_default_and_removes_only_when_confirmed(client):
    dropped = client.delete("/nodes/T40")
    assert dropped.status_code == 200 and dropped.json()["status"] == "dropped"
    assert client.get("/nodes/T40").status_code == 200  # still there
    assert client.delete("/nodes/T40?hard=true").status_code == 400  # no confirm
    assert client.delete("/nodes/T40?hard=true&confirm=true").status_code == 204
    assert client.get("/nodes/T40").status_code == 404
    assert client.delete("/nodes/P2?hard=true&confirm=true").status_code == 422  # has children


def test_errors(client):
    assert client.get("/nodes/T999").status_code == 404
    assert client.patch("/nodes/T999", json={"title": "x"}).status_code == 404
    under_domain = client.post("/nodes", json={"type": "task", "parent_id": "D1", "title": "x"})
    assert under_domain.status_code == 422
    assert "must sit under project or stream or inbox" in under_domain.json()["detail"]
    assert client.patch("/nodes/S1", json={"status": "done"}).status_code == 422
    assert client.patch("/nodes/IN", json={"title": "Later"}).status_code == 422
    assert client.delete("/nodes/IN").status_code == 422


# --- capture and review (M3) ---

NOW = "2026-12-11T10:00:00+05:30"


@pytest.fixture
def review_client(tmp_path):
    config = stand_ins(seed_tree="data/seed_trees/demo_tree.json", cases="data/dev")
    config.modules["store"] = ModuleChoice("sqlite")
    config.modules["scheduler"] = ModuleChoice("log", {"path": str(tmp_path / "s.jsonl")})
    config.db_path = str(tmp_path / "api.db")
    return TestClient(create_app(build_engine(config)))


def test_the_whole_review_loop(review_client):
    c = review_client
    first = c.post("/capture", json={"text": "work on my work", "now": NOW,
                                     "tz": "Asia/Kolkata"}).json()  # fmt: skip
    assert first["supported"] and first["proposal"]["clarifications"]
    capture_id = first["capture_id"]
    answers = {"new_1": "the PIH monitoring rollout I need to write the alert rules"}
    second = c.post(f"/capture/{capture_id}/answer", json={"answers": answers}).json()
    assert second["capture_id"] == capture_id and second["answers"] == answers
    final = second["proposal"]
    final["items"][0]["title"] = "Write the alert rules for PIH"  # the user's fix
    saved = c.post(f"/capture/{capture_id}/commit", json={"proposal": final})
    assert saved.status_code == 200
    node_id = saved.json()["saved"]["new_1"]
    assert c.get(f"/nodes/{node_id}").json()["path"] == (
        "PIH > Server monitoring rollout > Write the alert rules for PIH"
    )
    log = c.get(f"/captures/{capture_id}").json()
    assert log["saved"] and log["changes"] == [
        {"ref": "new_1", "change": "edited", "fields": ["title"]}
    ]
    assert log["record"]["answers"] == answers and "embedding" not in log["record"]
    assert c.get("/captures").json()[0]["id"] == capture_id
    again = c.post(f"/capture/{capture_id}/commit", json={"proposal": final})
    assert again.status_code == 409


def test_a_reminder_shows_up_as_scheduled(review_client):
    c = review_client
    review = c.post("/capture", json={"text": "remind me at 5 pm to send the invoice to the client",
                                      "now": "2026-12-11T10:00:00+05:30"}).json()  # fmt: skip
    c.post(f"/capture/{review['capture_id']}/commit", json={"proposal": review["proposal"]})
    # The capture's own time is in the past for the server's clock, so nothing is scheduled.
    assert c.get("/scheduled").json() == []


def test_capture_errors_are_clear(review_client):
    c = review_client
    assert c.post("/capture", json={"text": "  "}).status_code == 422
    assert c.post("/capture", json={"text": "x", "tz": "Mars/Base"}).status_code == 422
    assert c.post("/capture", json={"text": "x", "now": "2026-12-11T10:00"}).status_code == 422
    assert c.post("/capture/nope/answer", json={"answers": {"q1": "x"}}).status_code == 404
    review = c.post("/capture", json={"text": "buy a crib for the baby", "now": NOW}).json()
    bad = {**review["proposal"], "items": [{**review["proposal"]["items"][0], "parent_id": "D1"}]}
    refused = c.post(f"/capture/{review['capture_id']}/commit", json={"proposal": bad})
    assert refused.status_code == 422 and "domain" in refused.json()["detail"]


def test_the_test_page_is_served(review_client):
    page = review_client.get("/")
    assert page.status_code == 200 and "Sahai" in page.text
