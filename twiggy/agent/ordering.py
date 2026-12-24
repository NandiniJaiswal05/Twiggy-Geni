"""Atomic multi-dish selections and checkout previews."""

from .conversation import question, remember, reply
from .parsing import constraints, order_filters, quantity, subject


async def multi(parts, opts, money, cart, call, browse):
    if len(parts) > 12:
        return question("Can you send up to 12 dish types at a time?")
    portions = [quantity(part) for part in parts]
    bounds = money.bill(sum(portions))
    cap = bounds.high
    maximum = min(cart["budget"], cap if cap is not None else cart["budget"])
    plans = {cart["total"]: []}
    for part in parts:
        target = subject(part)
        if not target:
            return question(
                f"I couldn’t identify “{part}”. Which menu dish should I use? Your cart is unchanged."
            )
        qty = quantity(part)
        filters = {**opts, "sort": "price", "limit": 50}
        if money.each:
            filters.update(min_price=money.low, max_price=money.high)
        local, _ = constraints(part)
        for key in ("min_spice", "max_spice"):
            filters.pop(key, None)
            if key in local:
                filters[key] = local[key]
        matches = (await call("search_restaurants", **filters, **target))["matches"]
        if not matches:
            return reply(
                f"No eligible match for “{part}” in your city. Nothing was added. Try a different dish or check your preferences.",
                "blocked",
            )
        # Keep one representative for each attainable price instead of a
        # Cartesian product of restaurants. Bound the work on very large carts.
        by_price = {}
        for item in matches:
            by_price.setdefault(item["price"], item)
        next_plans = {}
        for subtotal, prefix in plans.items():
            for price, item in by_price.items():
                total = subtotal + price * qty
                if total <= maximum:
                    next_plans.setdefault(total, prefix + [item])
        if not next_plans:
            return reply(
                f"The combined order exceeds ₹{maximum}. Reduce a quantity or change the search budget. Nothing was added.",
                "blocked",
            )
        plans = dict(sorted(next_plans.items())[:1500])
    eligible = [price for price in plans if price >= bounds.low]
    if not eligible:
        return reply(
            "No combination fits that price range. Your cart is unchanged.", "blocked"
        )
    picks = plans[min(eligible, key=lambda price: abs(price - (bounds.target or 0)))]
    lines = [{"dish_id": i["id"], "quantity": q} for i, q in zip(picks, portions)]
    if browse:
        remember(bundle=lines, cap=cap, filters=order_filters(opts))
        return reply(
            "These dishes fit together. Add the full selection?",
            "bundle",
            bundle=[dict(i, quantity=q) for i, q in zip(picks, portions)],
            budget=money.describe(),
        )
    await call(
        "add_to_cart", items=lines, max_total=cap, expected_revision=cart["revision"]
    )
    result = await review(call, cap, opts)
    result["budget"] = money.describe()
    return result


async def review(call, cap=None, filters=None):
    order = await call("preview_order")
    key = order.pop("confirmation_id")
    if cap is not None and order["total"] > cap:
        remember()
        return reply(
            "That exceeds the requested total. Please reduce the quantity.", "blocked"
        )
    remember(key=key, cap=cap, filters=order_filters(filters or {}))
    names = ", ".join(f"{i['quantity']} × {i['name']}" for i in order["items"])
    count = len({i["restaurant_id"] for i in order["items"]})
    if count > 1:
        names = f"{count} separate deliveries: " + names
    extra = (
        " Orders above ₹2,000 need a second yes."
        if order["requires_double_confirmation"]
        else ""
    )
    return reply(
        f"{names} · ₹{order['total']} · {order['eta_minutes']} min.{extra} Place this order?",
        "preview",
        preview=order,
    )
