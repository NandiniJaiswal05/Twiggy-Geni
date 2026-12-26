"""One private seat per account and workspace. Only explicit picks are shared."""

import json
import secrets
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import commerce as c
from .. import store as s

router = APIRouter(prefix="/api/workspaces")


class NewSpace(BaseModel):
    name: str = Field(min_length=1, max_length=42)


class Invitation(BaseModel):
    code: str = Field(min_length=1, max_length=100)


class Removal(BaseModel):
    member: str


class Pick(BaseModel):
    dish_id: str
    remove: bool = False


def registered(con):
    person = con.execute(
        "SELECT email,profile FROM users WHERE id=?", (s.principal.get(),)
    ).fetchone()
    if not person["email"]:
        raise HTTPException(403, "Sign in to use workspaces.")
    return person


def require(con, owner=False):
    wid = s.workspace.get()
    row = con.execute("SELECT owner FROM workspaces WHERE id=?", (wid,)).fetchone()
    if not row or s.resolve(con, s.principal.get(), wid) != s.user.get():
        raise HTTPException(404, "Workspace unavailable.")
    if owner and row[0] != s.principal.get():
        raise HTTPException(403, "Only the owner can manage members.")
    return wid


def enroll(con, wid):
    person = registered(con)
    uid = s.principal.get()
    if s.resolve(con, uid, wid):
        raise HTTPException(409, "You are already a member.")
    seat = con.execute(
        "INSERT INTO users(profile) VALUES(?)", (person["profile"],)
    ).lastrowid
    con.execute(
        "INSERT INTO memberships VALUES(?,?,?,?)",
        (wid, uid, seat, secrets.token_hex(10)),
    )
    return {"id": wid}


@router.post("")
def create(data: NewSpace):
    if not data.name.strip():
        raise HTTPException(422, "Enter a workspace name.")
    with s.db(True) as con:
        wid = secrets.token_urlsafe(16)
        con.execute(
            "INSERT INTO workspaces VALUES(?,?,?)",
            (wid, data.name.strip(), s.principal.get()),
        )
        return enroll(con, wid)


@router.post("/invite")
def invite():
    with s.db(True) as con:
        wid = require(con, owner=True)
        code = secrets.token_urlsafe(24)
        con.execute("DELETE FROM invites WHERE expires<=?", (time.time(),))
        con.execute(
            "INSERT INTO invites VALUES(?,?,?)",
            (s.digest(code), wid, time.time() + 3600),
        )
        return {"code": code}


@router.post("/join")
def join(data: Invitation):
    with s.db(True) as con:
        registered(con)
        key = s.digest(data.code.strip())
        row = con.execute(
            "SELECT wid FROM invites WHERE digest=? AND expires>?", (key, time.time())
        ).fetchone()
        if not row:
            raise HTTPException(404, "Invalid, expired or already used invitation.")
        con.execute("DELETE FROM invites WHERE digest=?", (key,))
        return enroll(con, row[0])


@router.post("/remove")
def remove(data: Removal):
    with s.db(True) as con:
        wid = require(con, owner=True)
        member = con.execute(
            "SELECT principal FROM memberships WHERE wid=? AND member=?",
            (wid, data.member),
        ).fetchone()
        deleted = con.execute(
            "DELETE FROM memberships WHERE wid=? AND member=? AND principal<>?",
            (wid, data.member, s.principal.get()),
        )
        if not deleted.rowcount:
            raise HTTPException(404, "Member unavailable.")
        if member:
            con.execute(
                "DELETE FROM workspace_items WHERE wid=? AND member=?",
                (wid, member[0]),
            )
        return {"ok": True}


@router.post("/share")
def share(data: Pick):
    with s.db(True) as con:
        wid = require(con, owner=data.remove)
        if data.remove:
            con.execute(
                "DELETE FROM shared WHERE wid=? AND dish=?", (wid, data.dish_id)
            )
            con.execute(
                "DELETE FROM workspace_items WHERE wid=? AND dish=?",
                (wid, data.dish_id.upper()),
            )
        else:
            values = json.loads(s.account(con)["cart"])
            dish_id = data.dish_id.upper()
            if dish_id not in values:
                raise HTTPException(400, "Only cart items can be shared.")
            con.execute("INSERT OR IGNORE INTO shared VALUES(?,?)", (wid, dish_id))
            con.execute(
                "INSERT OR REPLACE INTO workspace_items VALUES(?,?,?,?)",
                (wid, s.principal.get(), dish_id, values[dish_id]),
            )
        return {"ok": True}


def basket(con, wid):
    people = {
        row["id"]: row["email"] or "Workspace member"
        for row in con.execute(
            "SELECT u.id,u.email FROM memberships m JOIN users u ON u.id=m.principal WHERE m.wid=?",
            (wid,),
        )
    }
    totals = {
        member: {"email": email, "items": [], "subtotal": 0}
        for member, email in people.items()
    }
    items = []
    for row in con.execute(
        "SELECT member,dish,quantity FROM workspace_items WHERE wid=? ORDER BY member,dish",
        (wid,),
    ):
        dish = c.DISHES.get(row["dish"])
        if not dish:
            continue
        subtotal = dish["price"] * row["quantity"]
        item = {
            "id": dish["id"],
            "name": dish["name"],
            "price": dish["price"],
            "quantity": row["quantity"],
            "subtotal": subtotal,
            "member": row["member"],
            "member_email": people.get(row["member"], "Workspace member"),
        }
        items.append(item)
        if row["member"] not in totals:
            totals[row["member"]] = {
                "email": "Workspace member",
                "items": [],
                "subtotal": 0,
            }
        totals[row["member"]]["items"].append(item)
        totals[row["member"]]["subtotal"] += subtotal
    return {
        "items": items,
        "total": sum(item["subtotal"] for item in items),
        "members": list(totals.values()),
    }


@router.post("/order")
def order_together():
    """Import the workspace's shared basket into the owner's current cart."""
    with s.db(True) as con:
        wid = require(con, owner=True)
        shared = basket(con, wid)
        if not shared["items"]:
            raise HTTPException(
                409, "Share at least one dish before ordering together."
            )
        values = {}
        for item in shared["items"]:
            values[item["id"]] = values.get(item["id"], 0) + item["quantity"]
        row = s.account(con)
        existing = json.loads(row["cart"])
        missing = {
            dish: quantity - existing.get(dish, 0)
            for dish, quantity in values.items()
            if quantity > existing.get(dish, 0)
        }
        token = s.active.set(con)
        try:
            cart = (
                c.add_to_cart(
                    items=[
                        c.CartInput(dish_id=dish, quantity=quantity)
                        for dish, quantity in missing.items()
                    ],
                    expected_revision=row["revision"],
                )
                if missing
                else c.current(row)
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        finally:
            s.active.reset(token)
        return {"cart": cart.model_dump(), "basket": shared}


def info(con, p):
    uid, wid = s.principal.get(), s.workspace.get()
    choices = [
        dict(r)
        for r in con.execute(
            "SELECT id,name FROM workspaces w JOIN memberships m ON w.id=m.wid WHERE principal=? ORDER BY name",
            (uid,),
        )
    ]
    details = {
        "id": wid,
        "name": "Personal",
        "owner": False,
        "members": [],
        "shared": [],
    }
    if wid:
        require(con)
        w = con.execute("SELECT * FROM workspaces WHERE id=?", (wid,)).fetchone()
        details.update(name=w["name"], owner=w["owner"] == uid)
        details["basket"] = basket(con, wid)
        if details["owner"]:
            details["members"] = [
                dict(id=r["member"], email=r["email"], owner=r["principal"] == uid)
                for r in con.execute(
                    "SELECT member,principal,email FROM memberships JOIN users ON principal=id WHERE wid=?",
                    (wid,),
                )
            ]
        for row in con.execute(
            "SELECT dish FROM shared WHERE wid=? ORDER BY rowid DESC", (wid,)
        ):
            try:
                details["shared"].append(
                    c.build_cart({row[0]: 1}, p).items[0].model_dump()
                )
            except ValueError:
                continue
    return {"workspace": details, "workspaces": choices}
