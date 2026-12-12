"""The prototype's HTTP API. In M0: read the tree and edit it by hand.

The capture routes (/capture, /answer, /commit) are added in M3. The Flutter app replaces
this file; it talks to the engine directly.

Routes are `async` on purpose: they then run one at a time on the server's event loop, so
the single SQLite connection is never used by two requests at once.
"""

from fastapi import Body, FastAPI, HTTPException, Response

from core.config import load_config
from core.pipeline import Engine, build_engine
from core.tree_rules import TreeRuleError
from core.types import to_dict
from modules.store.interface import NotFound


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

    return app


class _errors_as_http:
    """Turn the store's errors into HTTP errors: 404 for a missing node, 422 for a broken rule."""

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        if isinstance(error, NotFound):
            raise HTTPException(404, f"no node with id {error.args[0]}") from error
        if isinstance(error, TreeRuleError):
            raise HTTPException(422, str(error)) from error
        return False
