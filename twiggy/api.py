"""HTTP composition root: bearer identity, routes, SSE, UI and MCP."""

import asyncio
import json
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, store
from . import commerce as c
from .chat import Message, run_turn
from .config import STATIC, settings
from .mcp_server import invoke, mcp, remote
from .persistence import Conflict
from .routes import groups, spaces
from .safeguards import RateWindow, RequestGuard
from .telemetry import RequestLog

origin = settings.public_origin


@asynccontextmanager
async def lifespan(app):
    store.init()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", version=__version__, lifespan=lifespan)
app.state.rates = RateWindow()
app.include_router(spaces.router)
app.include_router(groups.router)
public = {"/api/signup", "/api/login", "/api/eval/token", "/health", "/"}


@app.middleware("http")
async def identity(request: Request, call_next):
    path = request.url.path
    source = request.headers.get("origin")
    allowed = {origin} if origin else {"http://" + request.headers["host"]}
    if (
        source
        and source not in allowed
        and not (
            source.startswith(("http://localhost:", "http://127.0.0.1:"))
            and source.rsplit(":", 1)[1].isdigit()
            and path == "/mcp"
        )
    ):
        return JSONResponse({"detail": "Untrusted origin"}, 403)
    if path in public or path.startswith("/static/"):
        return await call_next(request)
    auth = request.headers.get("authorization", "").split()
    uid = (
        await asyncio.to_thread(store.identify, auth[1])
        if len(auth) == 2 and auth[0].lower() == "bearer"
        else None
    )
    if uid is None:
        return JSONResponse(
            {"detail": "Please sign in again."},
            401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    limited = app.state.rates.check("chat" if path == "/api/chat" else "account", uid)
    if limited is not None:
        return limited
    wid = request.headers.get("x-workspace", "")

    def resolve_seat():
        with store.db() as con:
            return store.resolve(con, uid, wid)

    seat = await asyncio.to_thread(resolve_seat) if wid else uid
    if not seat:
        return JSONResponse({"detail": "Workspace unavailable."}, 404)
    request.state.token = auth[1]
    store.user.set(seat)
    store.principal.set(uid)
    store.workspace.set(wid)
    store.thread.set(
        store.digest(auth[1] + ":" + request.headers.get("x-conversation", "")).hex()
    )
    return await call_next(request)


app.add_middleware(RequestGuard, rates=app.state.rates)
if settings.http_logs:
    app.add_middleware(RequestLog)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Never echo credential values or invite codes in validation errors.
    return JSONResponse(
        {"detail": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]}, 422
    )


@app.get("/health")
def health():
    return {
        "version": 4,
        "release": __version__,
        "storage": "firestore" if store.cloud else "sqlite",
        "encoder": "all-MiniLM-L6-v2",
        "restaurants": len(c.RESTAURANTS),
        "dishes": len(c.DISHES),
    }


@app.exception_handler(Conflict)
async def concurrent_checkpoint(request: Request, exc: Conflict):
    return JSONResponse(
        {"detail": "State changed. Refresh and review before continuing."}, 409
    )


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=160)
    password: str = Field(min_length=8, max_length=128)
    profile: store.Profile = Field(default_factory=store.Profile)


class DeliveryUpdate(BaseModel):
    instructions: str = Field(default="", max_length=280)
    message: str = Field(default="", max_length=280)


@app.post("/api/eval/token")
def evaluate(profile: store.Profile):
    return {"token": store.create(profile)}


@app.post("/api/signup")
def signup(data: Credentials):
    try:
        return {"token": store.create(data.profile, data.email.lower(), data.password)}
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Email already in use. Try signing in.")


@app.post("/api/login")
def login(data: Credentials):
    try:
        return {"token": store.login(data.email.lower(), data.password)}
    except ValueError as exc:
        raise HTTPException(401, str(exc))


@app.post("/api/logout")
def logout(request: Request):
    with store.db(True) as con:
        con.execute(
            "DELETE FROM sessions WHERE digest=?", (store.digest(request.state.token),)
        )
    return {"ok": True}


@app.get("/api/state")
def state():
    with store.db() as con:
        row = store.account(con)
        p = store.Profile.model_validate_json(row["profile"])
        return dict(
            profile=p.model_dump(),
            email=con.execute(
                "SELECT email FROM users WHERE id=?", (store.principal.get(),)
            ).fetchone()[0],
            revision=row["revision"],
            **spaces.info(con, p),
            cart=c.current(row),
            orders=c.history(con),
        )


@app.put("/api/profile")
def edit(p: store.Profile):
    with store.db(True) as con:
        try:
            c.build_cart(json.loads(store.account(con)["cart"]), p)
        except ValueError:
            raise HTTPException(409, "Remove incompatible items from your cart first.")
        con.execute(
            "UPDATE users SET profile=?,preview=NULL,chat='{}',revision=revision+1 WHERE id=?",
            (p.model_dump_json(), store.user.get()),
        )
        con.execute("DELETE FROM conversations WHERE seat=?", (store.user.get(),))
    return state()


@app.post("/api/orders/{order_id}/delivery")
def update_delivery(order_id: str, data: DeliveryUpdate):
    try:
        return c.update_delivery(
            order_id, instructions=data.instructions, message=data.message
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/tools/{tool}")
async def commerce(tool: str, params: dict):
    try:
        return await invoke(tool, **params)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


def sse(data):
    return "data: " + json.dumps(data, ensure_ascii=False) + "\n\n"


@app.post("/api/chat")
async def chat(message: Message):
    # Tool starts are visible immediately, but never emit a bill before commit.
    loop = asyncio.get_running_loop()
    events = asyncio.Queue()

    def publish(event):
        loop.call_soon_threadsafe(events.put_nowait, event)

    worker = asyncio.create_task(asyncio.to_thread(run_turn, message, publish))
    worker.add_done_callback(lambda task: events.put_nowait(None))
    first = await events.get()
    if first is None:
        await worker  # Preserve HTTP errors for stale requests before sending headers.

    async def stream():
        event = first
        while event is not None:
            yield sse(event)
            event = await events.get()
        result = await worker
        for index, word in enumerate(result["text"].split(" ")):
            yield sse({"delta": (" " if index else "") + word})
        yield sse({"done": result})

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/events")
async def events(request: Request):
    async def changes():
        last = None
        for tick in range(90):
            if (
                await asyncio.to_thread(store.identify, request.state.token)
                != store.principal.get()
            ):
                yield sse({"revoked": True})
                return
            try:
                snapshot = await asyncio.to_thread(state)
            except HTTPException:
                yield sse({"removed": True})
                return
            if snapshot != last:
                last = snapshot
                yield sse(
                    {
                        **snapshot,
                        "orders": [o.model_dump() for o in snapshot["orders"]],
                        "cart": snapshot["cart"].model_dump(),
                    }
                )
            elif tick % 10 == 0:
                yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        changes(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/")
async def home():
    return FileResponse(
        STATIC / "index.html",
        headers={
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        },
    )


app.mount("/static", StaticFiles(directory=STATIC))
app.mount("/", remote)
