"""One-hour group baskets. Contributions are explicit copies, never private cart access."""

import json
import secrets
import time
from collections import Counter
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import commerce as c
from .. import store as s

router = APIRouter(prefix="/api/groups")


class Action(BaseModel):
    code: str = Field(min_length=30, max_length=64)
    action: Literal["view", "share", "withdraw", "close", "import"]
    version: int | None = None
    revision: int | None = None


def registered(con):
    actor = s.account(con)
    if s.workspace.get() or not actor["email"]:
        raise HTTPException(403, "Sign in to a personal account to join a group order.")
    return actor


@router.post("/start")
def start():
    with s.db(True) as con:
        host = registered(con)
        code = secrets.token_urlsafe(32)
        con.execute(
            "DELETE FROM group_drafts WHERE expires<=? OR host=?",
            (time.time(), host["id"]),
        )
        con.execute(
            "INSERT INTO group_drafts(digest,host,expires) VALUES (?,?,?)",
            (s.digest(code), host["id"], time.time() + 3600),
        )
        return {"code": code}


def combined(con, key, host, check):
    shared = Counter()
    mine = {}
    for row in con.execute(
        "SELECT users.*,contributions.items FROM contributions JOIN users ON users.id=contributor WHERE draft=?",
        (key,),
    ):
        values = json.loads(row["items"])
        if check:
            c.require_compatible(c.current(row, values))
        if row["id"] == s.user.get():
            mine = values
        shared.update(values)
    if check:
        if len(shared) > 50 or sum(shared.values()) > 99:
            raise ValueError("Group limit reached")
        c.require_compatible(
            c.current(host, Counter(json.loads(host["cart"])) + shared)
        )
    return shared, mine


@router.post("")
def group(request: Action):
    key = s.digest(request.code)
    action = request.action
    with s.db(action != "view") as con:
        actor = registered(con)
        draft = con.execute(
            "SELECT * FROM group_drafts WHERE digest=? AND expires>?",
            (key, time.time()),
        ).fetchone()
        if not draft:
            raise HTTPException(404, "This group link has expired or closed.")
        owner = draft["host"] == actor["id"]
        if action != "view" and owner != (action in ("close", "import")):
            raise HTTPException(403, "This action is unavailable for your role.")
        version = draft["version"]
        if action != "view" and (
            request.version != version
            or (action in ("share", "import") and actor["revision"] != request.revision)
        ):
            raise HTTPException(409, "The basket changed. Refresh and check it again.")
        host = con.execute(
            "SELECT * FROM users WHERE id=?", (draft["host"],)
        ).fetchone()
        if action == "share":
            if not json.loads(actor["cart"]):
                raise HTTPException(409, "Choose items in your personal cart first.")
            con.execute(
                "INSERT OR REPLACE INTO contributions VALUES(?,?,?)",
                (key, actor["id"], actor["cart"]),
            )
        elif action == "withdraw":
            con.execute(
                "DELETE FROM contributions WHERE draft=? AND contributor=?",
                (key, actor["id"]),
            )
        if action in ("share", "withdraw"):
            version += 1
            con.execute(
                "UPDATE group_drafts SET version=? WHERE digest=?", (version, key)
            )
        try:
            shared, mine = combined(con, key, host, action in ("share", "import"))
            if action == "import":
                if not shared:
                    raise HTTPException(409, "No shared items yet.")
                token = s.active.set(con)
                try:
                    c.add_to_cart(
                        items=[
                            c.CartInput(dish_id=d, quantity=q)
                            for d, q in shared.items()
                        ],
                        expected_revision=request.revision,
                    )
                finally:
                    s.active.reset(token)
        except ValueError:
            raise HTTPException(
                409,
                "Check everyone’s city, dietary settings, quantities and budget. No items were added.",
            ) from None
        if action in ("close", "import"):
            con.execute("DELETE FROM group_drafts WHERE digest=?", (key,))
            return {"closed": True}
        items = [
            dict(
                id=d,
                name=c.DISHES[d]["name"],
                price=c.DISHES[d]["price"],
                quantity=q,
                mine=mine.get(d, 0),
            )
            for d, q in shared.items()
        ]
        return dict(
            owner=owner,
            items=items,
            version=version,
            expires=draft["expires"],
            city=c.effective_profile(host).city,
            total=sum(i["price"] * i["quantity"] for i in items),
        )
