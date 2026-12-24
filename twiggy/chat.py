"""Transactional turn execution, savepoint rollback and nonce replay."""

import asyncio
import json
import time

from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import commerce as c
from . import store
from .agent.planner import respond
from .agent.understanding import interpret
from .mcp_server import invoke
from .routes import spaces


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=900)
    request_id: str | None = Field(default=None, min_length=8, max_length=80)
    revision: int | None = None


def run_turn(message, publish):
    trace = []
    # Model inference must not block other carts behind a database write lock.
    meaning = interpret(message.text)

    async def call(tool, **args):
        trace.append({"tool": tool, "args": {} if tool == "place_order" else args})
        publish(trace[-1])
        result = await invoke(tool, **args)
        if (
            tool == "add_to_cart"
            and args.get("max_total") is not None
            and result["items"]
        ):
            # Convert the search ceiling to a cart-wide limit at first selection.
            with store.db(True) as con:
                c.set_limits(con, cap=min(args["max_total"], result["budget"]))
        return result

    with store.db(True) as con:
        if store.workspace.get():
            spaces.require(con)
        identity = (store.user.get(), store.thread.get(), message.request_id)
        fingerprint = store.digest(message.text)
        if message.request_id:
            con.execute("DELETE FROM turns WHERE created<?", (time.time() - 86400,))
            prior = con.execute(
                "SELECT * FROM turns WHERE seat=? AND thread=? AND nonce=?", identity
            ).fetchone()
            if prior:
                if prior["input_hash"] != fingerprint:
                    raise HTTPException(409, "Message identifier already used.")
                events, result = json.loads(prior["response"])
                for event in events:
                    publish(event)
                return result
        if (
            message.revision is not None
            and message.revision != store.account(con)["revision"]
        ):
            raise HTTPException(
                409, "The cart changed. Review it again before continuing."
            )
        token = store.active.set(con)
        con.execute("SAVEPOINT turn")
        try:
            result = asyncio.run(respond(meaning, call))
            # Only the planner can consume approval IDs. Even completed orders
            # carry an optional field in the shared MCP schema.
            for record in [
                result.get("order", {}),
                result.get("preview", {}),
                *result.get("orders", []),
            ]:
                record.pop("confirmation_id", None)
            result["corrections"] = meaning.corrections
        except ValueError as exc:
            con.execute("ROLLBACK TO turn")
            prior = json.loads(store.conversation(con))
            prior.pop("key", None)
            store.save_chat(con, json.dumps(prior))
            result = {
                "text": str(exc),
                "kind": "blocked",
                "suggestions": ["Show those again"] if prior.get("search") else [],
            }
        finally:
            store.active.reset(token)
        con.execute("RELEASE turn")
        if message.request_id:
            con.execute(
                "INSERT INTO turns VALUES(?,?,?,?,?,?)",
                (*identity, fingerprint, json.dumps([trace, result]), time.time()),
            )
        return result
