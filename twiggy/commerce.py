"""The eight commerce operations. No tool accepts a user id or a quoted price."""

import json
import math
import secrets
import time
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .config import CATALOGUE as DATA
from .config import settings
from .store import CENTRES, Diet, Profile, account, db, exclusions, user

RESTAURANTS = {
    r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text("utf8"))
}
for restaurant in RESTAURANTS.values():
    # Free text is neither needed for ranking nor trusted as instructions.
    del restaurant["description"]
DISHES = {d["id"]: d for d in json.loads((DATA / "dishes.json").read_text("utf8"))}
MENUS = {rid: [] for rid in RESTAURANTS}
for dish in DISHES.values():
    MENUS[dish["restaurant_id"]].append(dish)
STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
STEP_SECONDS = settings.step_seconds
# Source data includes dishes at zero even though the dataset notes say 1–5.
Spice = Annotated[int, Field(ge=0, le=5)]


class Dish(BaseModel):
    id: str
    name: str
    restaurant_id: str
    restaurant: str
    cuisine: str
    price: int
    rating: float
    veg_type: str
    allergens: list[str]
    spice_level: int
    jain_friendly: bool
    prep_minutes: int
    eta_minutes: int


class Menu(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    travel_minutes: int
    dishes: list[Dish]


class Results(BaseModel):
    restaurants: list[Menu]
    matches: list[Dish]
    corrections: dict[str, str] = Field(default_factory=dict)


class Line(Dish):
    quantity: int


class Delivery(BaseModel):
    restaurant_id: str
    restaurant: str
    subtotal: int
    eta_minutes: int


class Cart(BaseModel):
    items: list[Line]
    total: int
    eta_minutes: int
    budget: int
    revision: int = 0
    deliveries: list[Delivery] = Field(default_factory=list)
    excluded: list[str] = Field(default_factory=list)
    order_diet: Diet | None = None
    issues: list[str] = Field(default_factory=list)


class CartInput(BaseModel):
    dish_id: str = Field(pattern=r"^[Dd]\d{4}$")
    quantity: int = Field(default=1, ge=1, le=99, strict=True)


class Preview(Cart):
    confirmation_id: str
    expires_at: float
    requires_double_confirmation: bool


class DeliveryPartner(BaseModel):
    id: str
    name: str
    phone: str
    vehicle: str
    rating: float


class DeliveryMessage(BaseModel):
    sent_at: float
    text: str


class Order(Cart):
    order_id: str | None = None
    order_ids: list[str] = Field(default_factory=list)
    checkout_id: str | None = None
    status: Literal[
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
        "CANCELLED",
        "CONFIRM_AGAIN",
    ]
    confirmation_id: str | None = None
    created: float | None = None
    expires_at: float | None = None
    delivery_partner: DeliveryPartner | None = None
    delivery_instructions: str = ""
    delivery_messages: list[DeliveryMessage] = Field(default_factory=list)


PARTNERS = (
    ("Aarav Mehta", "bike", 4.8),
    ("Priya Nair", "scooter", 4.9),
    ("Kabir Singh", "bike", 4.7),
    ("Ananya Rao", "scooter", 4.8),
)


def delivery_partner(order_id):
    """Return deterministic synthetic partner details for a simulated delivery."""
    index = int(order_id[-2:], 16) % len(PARTNERS)
    name, vehicle, rating = PARTNERS[index]
    return DeliveryPartner(
        id="DP-" + order_id[-6:],
        name=name,
        phone="+91 ••••• " + order_id[-4:],
        vehicle=vehicle,
        rating=rating,
    )


def travel(r, p):
    lat, lng = CENTRES[p.city] if p.lat is None else (p.lat, p.lng)
    dy = math.radians(lat - r["lat"])
    dx = math.radians(lng - r["lng"])
    a = (
        math.sin(dy / 2) ** 2
        + math.cos(math.radians(lat))
        * math.cos(math.radians(r["lat"]))
        * math.sin(dx / 2) ** 2
    )
    km = 12742 * math.asin(math.sqrt(min(1, a)))
    return math.ceil(km * 60 / 25)


def fits(d, diet):
    if diet == "jain":
        return d["veg_type"] == "veg" and d["jain_friendly"]
    if diet == "veg":
        return d["veg_type"] == "veg"
    return diet == "nonveg" or d["veg_type"] in ("veg", "egg")


def describe(d, r, minutes):
    return Dish(
        **d,
        restaurant=r["name"],
        cuisine=r["cuisine"],
        eta_minutes=d["prep_minutes"] + minutes,
    )


def effective_profile(row):
    p = Profile.model_validate_json(row["profile"])
    limits = json.loads(row["limits"])
    p.allergens = sorted(set(p.allergens).union(limits.get("exclude_allergens", [])))
    p.budget = min(p.budget, limits.get("cap", p.budget))
    if limits.get("diet"):
        p.diet = min(
            (p.diet, limits["diet"]), key=("jain", "veg", "eggetarian", "nonveg").index
        )
    return p


def profile():
    with db() as con:
        return effective_profile(account(con))


def set_limits(con, *, cap=None, diet=None, exclude_allergens=(), reset=False):
    """Tighten this cart only. An explicit new price may revise its chat cap."""
    row = account(con)
    old = json.loads(row["limits"])
    limits = {} if reset else old.copy()
    if cap is not None:
        limits["cap"] = cap
    if exclude_allergens:
        limits["exclude_allergens"] = sorted(
            set(limits.get("exclude_allergens", [])).union(
                exclusions(exclude_allergens)
            )
        )
    if diet in ("veg", "jain") and limits.get("diet") != "jain":
        limits["diet"] = diet
    if limits != old:
        con.execute(
            "UPDATE users SET limits=?, preview=NULL,revision=revision+1 WHERE id=?",
            (json.dumps(limits), user.get()),
        )


def get_menu(restaurant_id: str) -> Menu:
    """List menu items compatible with this user's diet, allergens and unit budget. Closed menus are read-only."""
    p = profile()
    r = RESTAURANTS.get(restaurant_id.upper())
    if not r or p.city != r["city"]:
        raise ValueError("Restaurant unavailable in your city.")
    minutes = travel(r, p)
    items = [
        describe(d, r, minutes)
        for d in MENUS[r["id"]]
        if fits(d, p.diet)
        and not set(d["allergens"]).intersection(p.allergens)
        and d["price"] <= p.budget
    ]
    return Menu(**r, travel_minutes=minutes, dishes=items)


def search_restaurants(
    query: str = "",
    cuisine: str = "",
    veg: bool | None = None,
    diet: Diet | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: int | None = None,
    min_rating: float = 0,
    max_eta: int | None = None,
    min_spice: Spice = 0,
    max_spice: Spice = 5,
    limit: Annotated[int, Field(ge=1, le=50)] = 12,
    sort: Literal["rating", "price", "eta"] = "rating",
    field: Literal["any", "dish", "restaurant"] = "any",
    restaurant_id: str | None = None,
    offset: Annotated[int, Field(ge=0, le=3000)] = 0,
    min_price: int = 0,
    near_price: int | None = None,
    meal_style: Literal[
        "fresh",
        "comfort",
        "rainy",
        "snack",
        "sweet",
        "filling",
        "breakfast",
        "treat",
        "bold",
    ]
    | None = None,
) -> Results:
    """Search open local restaurants. Filters narrow profile rules. INR per dish, ETA in minutes, min_rating for restaurants. Optional meal_style filters dish families across cuisines, not nutritional values."""
    p = profile()
    avoid = set(p.allergens + exclusions(exclude_allergens or []))
    from .agent.understanding import STYLES, correct

    normalized, corrections = correct(query)
    words = normalized.split()
    found, times = [], {}
    for rid, r in RESTAURANTS.items():
        if restaurant_id and rid != restaurant_id.upper():
            continue
        if not r["is_open"] or r["city"] != p.city or r["rating"] < min_rating:
            continue
        if cuisine.lower() not in r["cuisine"].lower():
            continue
        times[rid] = travel(r, p)
        for d in MENUS[rid]:
            if (
                meal_style
                and d["name"].lower().split(" (")[0] not in STYLES[meal_style]
            ):
                continue
            if (
                not fits(d, p.diet)
                or (diet and not fits(d, diet))
                or avoid.intersection(d["allergens"])
            ):
                continue
            if veg is not None and veg != (d["veg_type"] == "veg"):
                continue
            if not min_spice <= d["spice_level"] <= max_spice or d["price"] > p.budget:
                continue
            if max_price is not None and d["price"] > max_price:
                continue
            if d["price"] < min_price:
                continue
            if max_eta is not None and d["prep_minutes"] + times[rid] > max_eta:
                continue
            fields = (
                d["name"].lower(),
                r["name"].lower(),
                rid.lower(),
                d["id"].lower(),
            )
            if field == "dish":
                fields = (fields[0], fields[3])
            elif field == "restaurant":
                fields = (fields[1], fields[2])
            if any(all(word in value for word in words) for value in fields):
                found.append(describe(d, r, times[rid]))
    found.sort(
        key=lambda i: (
            abs(i.price - near_price) if near_price is not None else 0,
            {"price": i.price, "eta": i.eta_minutes, "rating": -i.rating}[sort],
            i.price,
            i.eta_minutes,
        )
    )
    groups = {}
    found = found[offset:]
    for item in found[:limit]:
        rid = item.restaurant_id
        if rid not in groups:
            groups[rid] = Menu(**RESTAURANTS[rid], travel_minutes=times[rid], dishes=[])
        groups[rid].dishes.append(item)
    return Results(
        restaurants=list(groups.values()),
        matches=found[:limit],
        corrections=corrections,
    )


def build_cart(values, p):
    items = []
    for did, qty in values.items():
        d = DISHES.get(did)
        if not d or not 1 <= qty <= 99:
            raise ValueError("Unknown dish or invalid quantity.")
        r = RESTAURANTS[d["restaurant_id"]]
        if not r["is_open"] or r["city"] != p.city:
            raise ValueError("Restaurant closed or outside your city.")
        if not fits(d, p.diet) or set(d["allergens"]).intersection(p.allergens):
            raise ValueError("Blocked by your diet or allergy settings.")
        items.append(Line(**describe(d, r, travel(r, p)).model_dump(), quantity=qty))
    total = sum(i.price * i.quantity for i in items)
    if total > p.budget:
        raise ValueError(
            f"That would cost ₹{total}, over your ₹{p.budget} budget. Reduce the quantity or edit your preferences."
        )
    groups = {}
    for line in items:
        delivery = groups.setdefault(
            line.restaurant_id,
            Delivery(
                restaurant_id=line.restaurant_id,
                restaurant=line.restaurant,
                subtotal=0,
                eta_minutes=0,
            ),
        )
        delivery.subtotal += line.price * line.quantity
        delivery.eta_minutes = max(delivery.eta_minutes, line.eta_minutes)
    return Cart(
        items=items,
        deliveries=list(groups.values()),
        total=total,
        budget=p.budget,
        eta_minutes=max((i.eta_minutes for i in items), default=0),
    )


def current(row, values=None):
    # Keep conflicting lines visible and removable after a new restriction.
    cart = build_cart(
        json.loads(row["cart"]) if values is None else values,
        Profile.model_validate_json(row["profile"]),
    )
    limits = json.loads(row["limits"])
    cart.excluded = limits.get("exclude_allergens", [])
    cart.order_diet = limits.get("diet")
    cart.budget = min(cart.budget, limits.get("cap", cart.budget))
    if cart.total > cart.budget:
        cart.issues.append(f"₹{cart.total} exceeds this order’s ₹{cart.budget} limit.")
    for line in cart.items:
        conflict = sorted(set(line.allergens).intersection(cart.excluded))
        if conflict:
            cart.issues.append(
                f"{line.name} lists {', '.join(conflict).replace('_', ' ')}."
            )
        if cart.order_diet and not fits(DISHES[line.id], cart.order_diet):
            cart.issues.append(
                f"{line.name} conflicts with your {cart.order_diet} request."
            )
    cart.revision = row["revision"]
    return cart


def require_compatible(cart):
    if cart.issues:
        raise ValueError(
            " ".join(cart.issues) + " Remove the conflicting items before checkout."
        )


def view_cart() -> Cart:
    """View your cart, total, budget and slowest delivery ETA."""
    with db() as con:
        return current(account(con))


def add_to_cart(
    dish_id: str | None = None,
    quantity: Annotated[int, Field(ge=0, le=99, strict=True)] = 1,
    action: Literal["add", "set", "swap", "clear"] = "add",
    replace_id: str | None = None,
    items: Annotated[list[CartInput], Field(min_length=1, max_length=50)] | None = None,
    expected_revision: int | None = None,
    max_total: int | None = None,
) -> Cart:
    """Add one dish_id or a batch of items [{dish_id,quantity}] atomically. Set zero removes; swap uses replace_id. Clear needs no IDs. Use expected_revision for stale edits, max_total for an extra INR cap."""
    with db(True) as con:
        row = account(con)
        if expected_revision is not None and row["revision"] != expected_revision:
            raise ValueError(
                "Cart changed on another device. Check the latest quantities."
            )
        values = json.loads(row["cart"])
        if action == "clear":
            if dish_id or items:
                raise ValueError("Clear takes no dishes.")
            values.clear()
        elif items:
            if dish_id or action != "add" or quantity != 1:
                raise ValueError("Use items alone for a batch add.")
            for entry in items:
                did = entry.dish_id.upper()
                values[did] = values.get(did, 0) + entry.quantity
        else:
            if not dish_id:
                raise ValueError("Choose a dish_id or items.")
            did = dish_id.upper()
            if action == "swap":
                if replace_id not in values:
                    raise ValueError("Choose an item in your cart to replace.")
                del values[replace_id]
            if quantity == 0:
                if did not in values or action != "set":
                    raise ValueError("Use set and zero to remove a cart item.")
                del values[did]
            else:
                values[did] = quantity + (0 if action == "set" else values.get(did, 0))
        reducing = action == "set" and quantity < json.loads(row["cart"]).get(did, 0)
        if action == "clear":
            con.execute("UPDATE users SET limits='{}' WHERE id=?", (user.get(),))
            row = account(con)
        cart = current(row, values)
        if not reducing:
            require_compatible(cart)
        if max_total is not None and cart.total > max_total:
            raise ValueError(f"This would exceed your requested limit of ₹{max_total}.")
        cart.revision = row["revision"] + 1
        con.execute(
            "UPDATE users SET cart=?,preview=NULL,revision=revision+1 WHERE id=?",
            (json.dumps(values), user.get()),
        )
        return cart


def save_preview(con, cart, second=False):
    data = dict(
        key=secrets.token_urlsafe(24),
        until=time.time() + 180,
        second=second,
        cart=cart.model_dump(),
    )
    con.execute("UPDATE users SET preview=? WHERE id=?", (json.dumps(data), user.get()))
    return data


def preview_order() -> Preview:
    """Preview the exact cart. Show it and wait for an explicit yes before using this single-use, 180-second confirmation_id."""
    with db(True) as con:
        cart = current(account(con))
        require_compatible(cart)
        if not cart.items:
            raise ValueError("Your cart is empty.")
        data = save_preview(con, cart)
        return Preview(
            **data["cart"],
            confirmation_id=data["key"],
            expires_at=data["until"],
            requires_double_confirmation=cart.total > 2000,
        )


def place_order(confirmation_id: str) -> Order:
    """Only after yes. For totals over ₹2,000, CONFIRM_AGAIN means ask again and use the replacement ID after a second yes."""
    with db(True) as con:
        row = account(con)
        data = json.loads(row["preview"] or "{}")
        if not data or data["key"] != confirmation_id or time.time() >= data["until"]:
            raise ValueError(
                "Invalid or expired confirmation. Preview your cart again."
            )
        cart = current(row)
        require_compatible(cart)
        if cart.model_dump() != data["cart"]:
            raise ValueError("Cart changed. Preview your cart again.")
        if cart.total > 2000 and not data["second"]:
            second = save_preview(con, cart, True)
            return Order(
                **data["cart"],
                status="CONFIRM_AGAIN",
                confirmation_id=second["key"],
                expires_at=second["until"],
            )
        now = time.time()
        groups = {}
        for item in cart.items:
            groups.setdefault(item.restaurant_id, {})[item.id] = item.quantity
        ids = [secrets.token_hex(6).upper() for _ in groups]
        for oid, values in zip(ids, groups.values()):
            part = build_cart(values, Profile.model_validate_json(row["profile"]))
            snapshot = dict(
                **part.model_dump(),
                checkout_id=ids[0],
                order_ids=ids,
                delivery_partner=delivery_partner(oid).model_dump(),
                delivery_instructions="",
                delivery_messages=[],
            )
            con.execute(
                "INSERT INTO orders(id,uid,created,snapshot,destination) VALUES(?,?,?,?,?)",
                (oid, user.get(), now, json.dumps(snapshot), row["profile"]),
            )
        con.execute(
            "UPDATE users SET cart='{}',limits='{}',preview=NULL,chat='{}',revision=revision+1 WHERE id=?",
            (user.get(),),
        )
        return Order(
            **data["cart"],
            order_id=ids[0],
            checkout_id=ids[0],
            order_ids=ids,
            created=now,
            status="PLACED",
        )


def as_order(row):
    if not row:
        raise ValueError("Order not found.")
    step = max(0, min(4, int((time.time() - row["created"]) / STEP_SECONDS)))
    return Order(
        **json.loads(row["snapshot"]),
        order_id=row["id"],
        created=row["created"],
        status="CANCELLED" if row["cancelled"] else STEPS[step],
    )


def lookup(con, oid):
    return as_order(
        con.execute(
            "SELECT * FROM orders WHERE uid=? AND id=?", (user.get(), oid)
        ).fetchone()
    )


def track_order(order_id: str) -> Order:
    """Track one of your orders by order_id."""
    with db() as con:
        return lookup(con, order_id)


def cancel_order(order_id: str) -> Order:
    """Cancel your order before it goes out for delivery."""
    with db(True) as con:
        order = lookup(con, order_id)
        if order.status in ("DELIVERED", "OUT_FOR_DELIVERY"):
            raise ValueError("Too late to cancel this order.")
        con.execute(
            "UPDATE orders SET cancelled=1 WHERE uid=? AND id=?", (user.get(), order_id)
        )
        return lookup(con, order_id)


def update_delivery(order_id: str, instructions: str = "", message: str = "") -> Order:
    """Persist customer delivery instructions or an in-app message."""
    instructions = instructions.strip()
    message = message.strip()
    if not instructions and not message:
        raise ValueError("Add an instruction or message first.")
    with db(True) as con:
        row = con.execute(
            "SELECT * FROM orders WHERE uid=? AND id=?", (user.get(), order_id)
        ).fetchone()
        order = as_order(row)
        if order.status in ("CANCELLED", "DELIVERED"):
            raise ValueError("This delivery is no longer active.")
        snapshot = json.loads(row["snapshot"])
        if instructions:
            snapshot["delivery_instructions"] = instructions
        if message:
            snapshot.setdefault("delivery_messages", []).append(
                {"sent_at": time.time(), "text": message}
            )
        con.execute(
            "UPDATE orders SET snapshot=? WHERE uid=? AND id=?",
            (json.dumps(snapshot), user.get(), order_id),
        )
        return lookup(con, order_id)


def history(con=None):
    if con is None:
        with db() as reader:
            return history(reader)
    rows = con.execute(
        "SELECT * FROM orders WHERE uid=? AND (created>=? OR id IN (SELECT id FROM orders WHERE uid=? ORDER BY created DESC LIMIT 50)) ORDER BY created DESC, rowid",
        (user.get(), time.time() - 4 * STEP_SECONDS, user.get()),
    )
    return [as_order(row) for row in rows]


TOOLS = [
    search_restaurants,
    get_menu,
    add_to_cart,
    view_cart,
    preview_order,
    place_order,
    track_order,
    cancel_order,
]
