"""The prototype's HTTP API and the test page.

Capture and review (M3): /capture, /capture/{id}/answer, /capture/{id}/commit, the capture
log under /captures, and the notifications still to come under /scheduled. The tree and its
manual edits (M0): /tree and /nodes. The test page in apps/web is served at /. The Flutter app
replaces this file; it talks to the engine directly.

Routes are `async` on purpose: they then run one at a time on the server's event loop, so
the single SQLite connection is never used by two requests at once.
"""

from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Body, FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles

from core.config import load_config
from core.corrections import corrections
from core.pipeline import AlreadySaved, Engine, build_engine
from core.tree_rules import TreeRuleError
from core.types import CaptureRecord, CheckedProposal, Proposal, from_dict, to_dict
from modules.store.interface import NotFound

WEB = Path(__file__).parents[1] / "web"
SUPPORTED = ("capture", "update")  # the intents the prototype acts on


def create_app(engine: Engine | None = None) -> FastAPI:
    """Build the app. With no engine given, one is built from config.yaml."""
    engine = engine or build_engine(load_config())
    app = FastAPI(title="Sahai capture engine (prototype)")

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    @app.get("/tree")
    async def tree() -> dict:
        """The full GTD tree: every node with its path, parents before their children."""
        return {
            "tz": engine.tz(),
            "nodes": [to_dict(n) for n in engine.tree()],
            "people": [to_dict(p) for p in engine.people()],
            "contexts": [to_dict(c) for c in engine.contexts()],
        }

    @app.post("/reindex")
    async def reindex() -> dict:
        """Embed the whole tree again, for example after changing the embedding model."""
        return {"embedded": engine.reindex()}

    @app.get("/nodes/{node_id}")
    async def get_node(node_id: str) -> dict:
        with _errors_as_http():
            return to_dict(engine.get_node(node_id))

    @app.post("/nodes", status_code=201)
    async def add_node(fields: dict = Body(...)) -> dict:  # noqa: B008
        """Create a node. Needs `type` and `title`, and `parent_id` unless it is a domain."""
        with _errors_as_http():
            return to_dict(engine.add_node(fields))

    @app.patch("/nodes/{node_id}")
    async def update_node(node_id: str, changes: dict = Body(...)) -> dict:  # noqa: B008
        """Change fields of a node. Send null to clear a field."""
        with _errors_as_http():
            return to_dict(engine.update_node(node_id, changes))

    @app.delete("/nodes/{node_id}")
    async def delete_node(node_id: str, hard: bool = False, confirm: bool = False):
        """Drop the node (status 'dropped'). With ?hard=true&confirm=true, remove it for good."""
        with _errors_as_http():
            if not hard:
                return to_dict(engine.drop_node(node_id))
            if not confirm:
                raise HTTPException(400, "a hard delete needs confirm=true as well")
            engine.delete_node(node_id)
            return Response(status_code=204)

    # --- capture and review (M3) ---

    @app.post("/capture")
    async def capture(body: dict = Body(...)) -> dict:  # noqa: B008
        """`text`, and the moment and time zone it was said in: `now` (ISO 8601 with offset)
        and `tz` (IANA). Both default to the server's clock and the tree's time zone."""
        text = (body.get("text") or "").strip()
        if not text:
            raise HTTPException(422, "text is empty")
        tz = body.get("tz") or engine.tz()
        now = _moment(body.get("now"), tz)
        record, checked = engine.start(text, now, tz)
        return _review(record, checked)

    @app.post("/capture/{capture_id}/answer")
    async def answer(capture_id: str, body: dict = Body(...)) -> dict:  # noqa: B008
        """`answers`: the user's answer to each question, by the question's item ref (or by
        "q1", "q2", ... for a question about no item)."""
        answers = {k: v.strip() for k, v in (body.get("answers") or {}).items() if v.strip()}
        if not answers:
            raise HTTPException(422, "no answers")
        with _errors_as_http():
            record, checked = engine.answer(capture_id, answers)
        return _review(record, checked)

    @app.post("/capture/{capture_id}/commit")
    async def commit(capture_id: str, body: dict = Body(...)) -> dict:  # noqa: B008
        """`proposal`: the user's final version, holding only the items and new people kept."""
        with _errors_as_http():
            final = from_dict(Proposal, body["proposal"])
            ids = engine.commit(capture_id, final, datetime.now(UTC))
        return {"capture_id": capture_id, "saved": ids}

    @app.get("/captures")
    async def captures(limit: int = 20) -> list[dict]:
        """The latest captures, newest first, each with what the user changed."""
        return [_logged(r, full=False) for r in engine.captures(limit)]

    @app.get("/captures/{capture_id}")
    async def get_capture(capture_id: str) -> dict:
        with _errors_as_http():
            return _logged(engine.get_capture(capture_id), full=True)

    @app.get("/scheduled")
    async def scheduled() -> list[dict]:
        """Notifications still to come, soonest first."""
        titles = {n.id: n.title for n in engine.tree()}
        return [{"node_id": node_id, "title": titles.get(node_id, node_id),
                 "at": at.isoformat(), "kind": kind}
                for node_id, at, kind in engine.scheduled()]  # fmt: skip

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")  # last: after every route
    return app


def _moment(value: str | None, tz: str) -> datetime:
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise HTTPException(422, f"unknown time zone {tz}") from error
    if not value:
        return datetime.now(zone)
    try:
        now = datetime.fromisoformat(value)
    except ValueError as error:
        raise HTTPException(422, "now must be ISO 8601") from error
    if now.tzinfo is None:
        raise HTTPException(422, "now needs its UTC offset")
    return now


def _review(record: CaptureRecord, checked: CheckedProposal) -> dict:
    proposal = to_dict(checked.proposal)
    return {
        "capture_id": record.id,
        "supported": checked.proposal.intent in SUPPORTED,
        "proposal": proposal,
        "flags": [to_dict(f) for f in checked.flags],
        "candidates": [hit.node.id for hit in record.candidates.nodes],
        "answers": record.answers or {},
    }


def _logged(record: CaptureRecord, full: bool) -> dict:
    out = {
        "id": record.id,
        "raw_text": record.raw_text,
        "created_at": record.created_at,
        "saved": record.final_output is not None,
        "changes": corrections(record.model_output, record.final_output),
    }
    if full:
        data = to_dict(record)
        data.pop("embedding", None)  # 384 numbers nobody reads
        out["record"] = data
    return out


class _errors_as_http:
    """Turn the store's errors into HTTP errors: 404 for a missing node, 422 for a broken rule."""

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        if isinstance(error, NotFound):
            raise HTTPException(404, f"nothing with id {error.args[0]}") from error
        if isinstance(error, AlreadySaved):
            raise HTTPException(409, "this capture was already saved") from error
        if isinstance(error, (TreeRuleError, ValueError, KeyError, TypeError)):
            raise HTTPException(422, str(error)) from error
        return False
