from core.tree_rules import make_path, node_errors, parent_allowed, sits_in_stream
from core.types import Node


def node(node_type, **extra) -> Node:
    return Node(id="X1", type=node_type, parent_id=None, title="x", status="open", path="x",
                created_at="", updated_at="", **extra)  # fmt: skip


def test_what_may_sit_under_what():
    assert parent_allowed("domain", None)
    assert parent_allowed("project", "domain") and parent_allowed("stream", "domain")
    assert parent_allowed("task", "project") and parent_allowed("task", "stream")
    assert parent_allowed("task", "inbox")
    assert parent_allowed("subtask", "task")
    # the owner's decision of 12 Dec 2026: a task never sits directly under a domain
    assert not parent_allowed("task", "domain")
    assert not parent_allowed("subtask", "subtask")
    assert not parent_allowed("project", "project")
    assert not parent_allowed("subtask", "inbox")


def test_path_ends_with_the_node_itself():
    assert make_path(None, "Personal") == "Personal"
    assert make_path("Personal > Money admin", "Pay bill") == "Personal > Money admin > Pay bill"


def test_a_stream_has_no_due_date_no_outcome_and_is_never_done():
    domain = node("domain")
    assert node_errors(node("stream"), domain, None) == []
    assert "a stream has no due date" in node_errors(node("stream", due="2027-01-01"), domain, None)
    assert node_errors(node("stream", outcome="x"), domain, None)
    done = node("stream")
    done.status = "done"
    assert "a stream cannot be marked done" in node_errors(done, domain, None)


def test_only_tasks_and_subtasks_inside_a_stream_repeat():
    domain, stream, project = node("domain"), node("stream"), node("project")
    task = node("task")
    repeating = {"repeat": "FREQ=DAILY"}
    assert sits_in_stream("task", stream, domain)
    assert sits_in_stream("subtask", task, stream)
    assert node_errors(node("task", **repeating), stream, domain) == []
    assert node_errors(node("subtask", **repeating), task, stream) == []
    assert node_errors(node("task", **repeating), project, domain)
    assert node_errors(node("subtask", **repeating), task, project)
    assert node_errors(node("task", **repeating), node("inbox"), None)
    assert node_errors(node("task", repeat_from="due"), stream, domain) == [
        "repeat_from needs a repeat rule"
    ]


def test_buckets_follow_the_type():
    domain, project = node("domain"), node("project")
    assert node_errors(node("project", gtd_bucket="project"), domain, None) == []
    assert node_errors(node("project", gtd_bucket="next_action"), domain, None)
    assert node_errors(node("stream", gtd_bucket="next_action"), domain, None)
    assert node_errors(node("task", gtd_bucket="project"), project, domain)
    assert node_errors(node("task", gtd_bucket="calendar"), project, domain) == []
