"""INR bounds use integers. Parse money separately from portions and ETA."""

import re
from dataclasses import dataclass

INR = r"(?:₹|rs\.?|inr|rupees?|rupaye)\s*"
NUMBER = (
    rf"(?:{INR})?(\d+)\b(?!\s*(?:min|hrs?|hours?|people|persons?|plates?|servings?))"
)
PM = r"(?:±|\+\s*/?\s*[-−]|plus\s*(?:or\s*)?minus)"


@dataclass
class Amount:
    low: int = 0
    high: int | None = None
    target: int | None = None
    each: bool = False

    def bill(self, n):
        if not self.each:
            return self
        return Amount(
            self.low * n,
            self.high * n if self.high is not None else None,
            self.target * n if self.target else None,
        )

    def describe(self):
        if self.high is None:
            return ""
        label = f"₹{self.low:,}–₹{self.high:,}" if self.low else f"Up to ₹{self.high:,}"
        return label + (" per serving" if self.each else " total")


def parse(text):
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text.lower())
    each = bool(re.search(r"\b(each|per (?:person|head|plate|serving))\b", text))
    flex = re.search(NUMBER + rf"\s*(?:{INR})?{PM}\s*" + NUMBER + r"(\s*%)?", text)
    bounds = re.search(
        r"(?:between\s+|from\s+)?" + NUMBER + r"\s*(?:-|–|to|and)\s*" + NUMBER, text
    )
    if flex:
        price, spread = int(flex[1]), int(flex[2])
        if flex[3]:
            spread = price * spread // 100
        result = Amount(max(0, price - spread), price + spread, price, each)
    elif bounds and min(int(bounds[1]), int(bounds[2])) >= 10:
        result = Amount(int(bounds[1]), int(bounds[2]), None, each)
    else:
        if re.search(PM, text):
            raise ValueError("How much flexibility should I allow? Try ₹300 ± ₹50.")
        approx = re.search(
            r"(?:around|about|roughly|approx\.?|near|close to|lagbhag)\s*" + NUMBER,
            text,
        )
        limit = re.search(
            r"(under|below|less than|up to|upto|within|budget(?: of)?|at most|max(?:imum)?|not more than|<=|<)\s*[:=]?\s*"
            + NUMBER,
            text,
        )
        cash = re.search(INR + NUMBER, text) or re.search(
            NUMBER + rf"\s*(?:{INR}|ke andar|se kam|bucks|/-)", text
        )
        if approx:
            price = int(approx[1])
            spread = price // 10
            result = Amount(price - spread, price + spread, price, each)
        elif limit:
            result = Amount(
                high=int(limit[2])
                - int(limit[1] in ("under", "below", "less than", "<")),
                each=each,
            )
        elif cash:
            result = Amount(high=int(cash[1]) - int("se kam" in text), each=each)
        else:
            return Amount()
    if result.high < 1 or result.low > result.high or result.high > 1000000:
        raise ValueError(
            "Please give a positive budget, with the smaller amount first."
        )
    return result
