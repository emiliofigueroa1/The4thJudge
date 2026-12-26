"""Private GET-only API. Run from the repository root with python -m api.server."""

from collections import deque
from pathlib import Path
import secrets
import sqlite3
import time

from fastapi import APIRouter, Depends, FastAPI, Query, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBearer

from .store import Missing, snapshot

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parent / "runtime"
UI = HERE.parent / "frontend" / "classic"
FILES = {
    "arcade.js",
    "art.js",
    "arcade.css",
    "arena.png",
    "arena-mobile.png",
    "pixel.ttf",
    "press.ttf",
}
ASSETS = {"/", "/classic", "/screen.css", "/screen.js"} | {"/" + name for name in FILES}
HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; font-src 'self'; img-src 'self' https://ufc.com/images/styles/ https://www.ufc.com/images/styles/; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
}


def create_app(runtime=RUNTIME, *, dashboard_only=False, port=None):
    scheme = "http" if dashboard_only else "https"
    port = port or (8442 if dashboard_only else 8443)
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if not dashboard_only:
        token = (runtime / "token").read_text(encoding="ascii").strip()
        if len(token) < 32 or any(c.isspace() for c in token):
            raise ValueError("Private token missing or invalid")
    app = FastAPI(
        title="The4thJudge",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        description="Historical decision scores. Careers and ratings include finishes. "
        "All methods GET. Cursor next_offset is null on the final page. "
        "Compare X-Release-ID between requests. Missing cards carry status unavailable.",
    )
    hits = deque()

    @app.middleware("http")
    async def gate(request, call_next):
        host = request.headers.get("host", "").lower()
        path = request.url.path
        view = path.startswith("/archive/")
        error = None
        if (
            request.url.scheme != scheme
            or host not in hosts
            or request.headers.get("origin") not in (None, f"{scheme}://{host}")
        ):
            error = (403, "Invalid local address or origin", {})
        elif (dashboard_only or view) and (
            not request.client or request.client.host != "127.0.0.1"
        ):
            error = (403, "Local dashboard only", {})
        elif request.method != "GET":
            error = (405, "Read-only API", {"Allow": "GET"})
        elif path not in ASSETS:
            auth = request.headers.get("authorization", "")
            if view:
                if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
                    error = (403, "Local dashboard only", {})
            elif dashboard_only:
                error = (404, "Use the HTTPS API for this route", {})
            elif not secrets.compare_digest(auth.encode(), ("Bearer " + token).encode()):
                error = (401, "Bearer token required", {"WWW-Authenticate": "Bearer"})
            if not error:
                now = time.monotonic()
                while hits and now - hits[0] >= 60:
                    hits.popleft()
                if len(hits) >= 240:
                    error = (429, "Local request limit", {"Retry-After": "60"})
                else:
                    hits.append(now)
        if error:
            response = JSONResponse({"detail": error[1]}, status_code=error[0], headers=error[2])
        else:
            response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.exception_handler(Missing)
    async def missing(request, exc):
        return JSONResponse({"detail": "No such " + str(exc)}, status_code=404)

    @app.exception_handler(sqlite3.Error)
    async def unavailable(request, exc):
        return JSONResponse({"detail": "Published snapshot unavailable"}, status_code=503)

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(UI / "arcade.html")

    def asset(name):
        def serve():
            return FileResponse(UI / name)

        return serve

    for name in FILES:
        app.add_api_route("/" + name, asset(name), methods=["GET"], include_in_schema=False)

    @app.get("/classic", include_in_schema=False)
    def classic():
        return FileResponse(UI / "index.html")

    @app.get("/screen.js", include_in_schema=False)
    def script():
        return FileResponse(UI / "screen.js", media_type="text/javascript")

    @app.get("/screen.css", include_in_schema=False)
    def styles():
        return FileResponse(UI / "screen.css", media_type="text/css")

    @app.get("/openapi.json", include_in_schema=False)
    def reference():
        return app.openapi()

    def store(response: Response):
        with snapshot(runtime / "serving.sqlite") as published:
            response.headers["X-Release-ID"] = str(published.release.get("release_id", ""))
            response.headers["X-Latest-Event"] = str(published.release.get("latest_event", ""))
            yield published

    # The gate authenticates before FastAPI parses routes, parameters or documentation.
    router = APIRouter(prefix="/api/v1", dependencies=[Depends(HTTPBearer())])
    start = Query(0, ge=0, le=10000000)
    size = Query(25, ge=1, le=100)
    searchtext = Query("", max_length=90)
    group = Query("ALL", min_length=1, max_length=90)

    @router.get("/fighters", tags=["Fighters"])
    def fighters(
        search: str = searchtext, offset: int = start, limit: int = size, db=Depends(store)
    ):
        """Search recorded names and nicknames. Returns IDs and names in alphabetical order."""
        return db.fighters(search, offset, limit)

    @router.get("/fighters/{fighter_id}", tags=["Fighters"])
    def profile(fighter_id: str, db=Depends(store)):
        """Recorded profile. Height, reach and birth date use source formatting."""
        return db.fighter(fighter_id)

    @router.get("/fighters/{fighter_id}/fights", tags=["Fighters"])
    def history(fighter_id: str, offset: int = start, limit: int = size, db=Depends(store)):
        """All linked results, including finishes, newest first. Both fighter IDs and results included."""
        return db.history(fighter_id, offset, limit)

    @router.get("/fighters/{fighter_id}/statistics", tags=["Fighters"])
    def career(fighter_id: str, division: str = group, db=Depends(store)):
        """Latest career summary. Accuracy is a fraction. Control is seconds per 15 minutes."""
        return db.statistics(fighter_id, division)

    @router.get("/fights", tags=["Decisions"])
    def fights(
        search: str = searchtext,
        event_id: str = "",
        fighter_id: str = "",
        division: str = "",
        offset: int = start,
        limit: int = size,
        db=Depends(store),
    ):
        """Decisions only. Search either name, an event or an exact fight ID. Meeting counts include earlier finishes."""
        return db.decisions(search, event_id, fighter_id, division, offset, limit)

    @router.get("/fights/{fight_id}", tags=["Decisions"])
    def decision(fight_id: str, db=Depends(store)):
        """Official decision metadata. first_id and second_id map to sides 1 and 2."""
        return db.decision(fight_id)

    @router.get("/fights/{fight_id}/rounds", tags=["Decisions"])
    def rounds(
        fight_id: str, number: int = Query(None, alias="round", ge=1, le=99), db=Depends(store)
    ):
        """Raw records for both sides, optionally one round. Time in seconds. Unknown values are null."""
        return db.evidence(fight_id, "rounds", number)

    @router.get("/fights/{fight_id}/judges", tags=["Judging"])
    def judges(fight_id: str, db=Depends(store)):
        """Judge totals and source checks in fighter_order. Rounds are empty for totals-only evidence. Conflicting panels are held for review."""
        return db.evidence(fight_id, "judges")

    @router.get("/fights/{fight_id}/scorecards", tags=["Judging"])
    def cards(fight_id: str, db=Depends(store)):
        """Per-judge recorded points by round, with source. Missing rounds are never inferred."""
        return db.evidence(fight_id, "scorecards")

    @router.get("/fights/{fight_id}/statistical-scorecard", tags=["Judging"])
    def statistical(fight_id: str, db=Depends(store)):
        """Independent 0–100 scores per side per round. winner_side 0 means even, 1 first, 2 second."""
        return db.evidence(fight_id, "statistical-scorecard")

    @router.get("/rankings", tags=["Ratings"])
    def rankings(
        division: str = group,
        include_provisional: bool = False,
        offset: int = start,
        limit: int = size,
        db=Depends(store),
    ):
        """Global or divisional ratings. Provisional entries hidden by default."""
        return db.rankings(division, include_provisional, offset, limit)

    @router.get("/fighters/{fighter_id}/elo", tags=["Ratings"])
    def elo(
        fighter_id: str,
        division: str = group,
        offset: int = start,
        limit: int = size,
        db=Depends(store),
    ):
        """Global or divisional rating and history. Each record includes before and after."""
        return db.elo(fighter_id, division, offset, limit)

    @router.get("/divisions/{division}/statistics", tags=["Distributions"])
    def distributions(division: str, db=Depends(store)):
        """Completed five-minute fighter-rounds. Each metric lists count, mean and quartiles."""
        return db.distributions(division)

    app.include_router(router)
    # Only the reads used on screen are available without a token. Keep the
    # script API and its OpenAPI contract separate from these local views.
    archive = APIRouter(prefix="/archive", include_in_schema=False)
    archive.get("/fights")(fights)
    archive.get("/fights/{fight_id}/rounds")(rounds)
    archive.get("/fights/{fight_id}/judges")(judges)
    archive.get("/fights/{fight_id}/statistical-scorecard")(statistical)
    archive.get("/rankings")(rankings)
    archive.get("/openapi.json")(reference)
    from .arcade import mount

    mount(archive, store, runtime)
    app.include_router(archive)
    return app


if __name__ == "__main__":
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dashboard-only", action="store_true", help="Local browser view on port 8442"
    )
    parser.add_argument("--port", type=int, help="Alternate loopback port for a side-by-side run")
    args = parser.parse_args()
    dashboard = args.dashboard_only
    port = args.port if args.port is not None else (8442 if dashboard else 8443)
    if not 1024 <= port <= 65535:
        parser.error("Provide a port between 1024 and 65535")
    tls = (
        {}
        if dashboard
        else {"ssl_keyfile": str(RUNTIME / "tls.key"), "ssl_certfile": str(RUNTIME / "tls.crt")}
    )
    uvicorn.run(
        create_app(dashboard_only=dashboard, port=port),
        host="127.0.0.1",
        port=port,
        access_log=False,
        proxy_headers=False,
        **tls,
    )
