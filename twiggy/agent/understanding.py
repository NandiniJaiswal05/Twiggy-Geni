"""Local neural retrieval. The shared index contains public phrases only."""

import json
import re
from dataclasses import dataclass

import numpy as np
import onnxruntime as rt
from rapidfuzz import process
from rapidfuzz.distance import DamerauLevenshtein
from tokenizers import Tokenizer

from ..config import CATALOGUE as CAT
from ..config import MODEL

EXAMPLES = json.loads((MODEL / "examples.json").read_text("utf8"))
STYLES = json.loads((MODEL / "meal_styles.json").read_text("utf8"))
MOOD_PICKS = {phrases[0]: mood for mood, phrases in EXAMPLES["moods"].items()}
# Weather needs an explicit cue. A semantic match for “it's pouring outside”
# also fires for “it's sunny outside”, so keep this out of the embedding bank.
MOOD_PICKS["Rainy day picks"] = "rainy"
RAIN = re.compile(
    r"\b(?:rain(?:y|ing|s)?|baa?rish|barsaa?t|monsoons?|drizzl(?:e|ing)|downpour|pouring (?:down|outside)|wet (?:day|evening|weather))\b"
)
RAIN_ENDED = re.compile(
    r"\b(?:(?:no|not|isn['’]t|stopped|no longer) (?:rain(?:ing|y)?|drizzling)|rain (?:has )?stopped)\b"
)
names = sorted(
    {
        d["name"].lower().split(" (")[0]
        for d in json.loads((CAT / "dishes.json").read_text("utf8"))
    }
)
cuisines = sorted(
    {
        r["cuisine"].lower()
        for r in json.loads((CAT / "restaurants.json").read_text("utf8"))
    }
)
vocab = set(" ".join(names + cuisines).split())
vocab.update(
    [
        "paneer",
        "peanut",
        "vegetarian",
        "gluten",
        "dairy",
        "shellfish",
        "soy",
        "cashew",
        "spicy",
        "allergy",
        "allergic",
        "budget",
        "under",
        "chicken",
        "dessert",
        "order",
        "remove",
        "swap",
        "delivery",
        "minute",
        "cheap",
        "cheaper",
        "faster",
    ]
)
aliases = {
    "dosai": "dosa",
    "sambhar": "sambar",
    "murgh": "chicken",
    "murg": "chicken",
    "chawal": "rice",
    "mithai": "desserts",
    "pulao": "pulao",
    "pneer": "paneer",
    "dahi": "curd",
    "moongfali": "peanut",
    "singdana": "peanut",
}
vocab = sorted(vocab)
protected = {
    "nice",
    "price",
    "should",
    "splice",
    "spice",
    "order",
    "reorder",
    "ordering",
    "enjoy",
    "need",
    "want",
    "none",
    "rice",
    "rule",
    "like",
    "place",
    "late",
    "remove",
    "hot",
    "mild",
    "food",
    "faster",
    "more",
    "than",
    "from",
    "full",
    "good",
    "only",
    "next",
    "time",
    "right",
    "post",
    "easy",
    "tasty",
    "little",
    "extra",
    "also",
    "chai",
    "coffee",
    "tea",
    "juice",
    "drink",
    "soda",
    "lassi",
    "cola",
    "sip",
    "water",
    "lemonade",
    "shake",
    "smoothie",
    "bina",
    "andar",
    "teekha",
    "tikha",
    "teekhi",
    "doodh",
    "pehla",
    "doosra",
    "teesra",
    "wala",
    "karo",
    "meal",
    "mine",
    "look",
    "pick",
    "just",
    "different",
    "again",
    "money",
    "cool",
    "home",
    "lunch",
    "ready",
    "with",
    "that",
    "side",
    "make",
    "this",
    "first",
    "second",
    "third",
}
protected.update({"cheapest", "fastest", "mildest", "spiciest", "quickest"})
protected.update(
    w
    for group in EXAMPLES.values()
    for phrases in group.values()
    for phrase in phrases
    for w in phrase.lower().split()
)


def correct(text):
    changes = {}

    def fix(m):
        word = m[0]
        if word in aliases:
            best = aliases[word]
        elif len(word) < 4 or word in vocab or word in protected:
            return word
        elif word.endswith("s") and word[:-1] in vocab:
            return word[:-1]
        else:
            hits = process.extract(
                word,
                vocab,
                scorer=DamerauLevenshtein.distance,
                score_cutoff=1 if len(word) < 6 else 2,
                limit=2,
            )
            if (
                not hits
                or (len(hits) > 1 and hits[0][1] == hits[1][1])
                or hits[0][1] / len(word) > 0.30
            ):
                return word
            best = hits[0][0]
        if best != word:
            changes[word] = best
        return best

    return re.sub(r"\b[a-z]+\b", fix, text.lower()), changes


options = rt.SessionOptions()
options.intra_op_num_threads = 2
options.inter_op_num_threads = 1
options.enable_cpu_mem_arena = False
net = rt.InferenceSession(
    str(MODEL / "encoder.onnx"), options, providers=["CPUExecutionProvider"]
)
tok = Tokenizer.from_file(str(MODEL / "tokenizer.json"))
tok.enable_padding()
tok.enable_truncation(max_length=192)


def encode(texts):
    tokens = tok.encode_batch(texts)
    ids = np.asarray([t.ids for t in tokens], dtype=np.int64)
    mask = np.asarray([t.attention_mask for t in tokens], dtype=np.int64)
    features = net.run(
        None,
        {
            "input_ids": ids,
            "attention_mask": mask,
            "token_type_ids": np.zeros_like(ids),
        },
    )[0]
    pooled = (features * mask[:, :, None].astype("float32")).sum(axis=1)
    return pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-8)


class Index:
    def __init__(self, examples):
        pairs = [
            (label, phrase) for label, phrases in examples.items() for phrase in phrases
        ]
        self.labels, phrases = zip(*pairs)
        self.matrix = np.vstack(
            [encode(list(phrases[i : i + 12])) for i in range(0, len(pairs), 12)]
        )

    def rank(self, query):
        scores = self.matrix @ query
        ranked = {}
        for i in np.argsort(-scores):
            ranked.setdefault(self.labels[i], float(scores[i]))
        return ranked


intent_index = Index(EXAMPLES["intent"])
conversation_index = Index(EXAMPLES["conversation"])
relation_index = Index(EXAMPLES["food_relation"])
mood_index = Index(EXAMPLES["moods"])
dish_index = Index({name: [name] for name in names})
drink_index = Index(
    {
        "beverage": [
            "something to drink",
            "a refreshing beverage",
            "I am thirsty",
            "something I can sip",
            "a cold drink with my food",
        ]
    }
)
DRINK = re.compile(
    r"\b(?:beverages?|drinks?|chai|chay|tea|coffee|coffees|lassi|chaas|buttermilk|milkshakes?|juices?|smoothies?|cola|soda|pepsi|coke|lemonade|nimbu pani|bottled water|soft drinks?|sip|thirsty)\b"
)

# Mask the subject so the same relationship generalizes across menu labels.
ALLERGEN = re.compile(
    r"\b(?:tree[ _-]?nuts?|nuts?|peanuts?|groundnuts?|dairy|milk|lactose|gluten|soya?|shellfish|eggs?)\b"
)
POSITION = re.compile(
    r"\b(?:the )?(?:first|second|third|fourth|last|middle|[1-4](?:st|nd|rd|th)|(?:option|choice|dish|number)\s*#?\s*(?:one|two|three|four|[1-4]))(?: one| dish| choice| option)?\b"
)


def food_relation(text, vector):
    # Explicit exclusion and factual questions take priority over similarity.
    if re.search(
        r"\b(?:no (?:allergy|restriction)|not allergic|no longer allergic|remove (?:the )?ingredient restriction)",
        text,
    ):
        return "clarify"
    if re.search(r"\b(?:is|are|was)\b.*\bingredient[ -]free\b", text) and not re.search(
        r"\b(?:need|avoid|allerg|intoleran)", text
    ):
        return "inspect"
    if re.search(
        r"\b(?:restrict\w*|allerg(?:ic|y|ies)|intoleran\w*|without|minus|avoid|exclude|skip|omit|except|cannot have|can.t (?:eat|have|tolerate)|leave .+ out|ingredient[ -]free|no ingredient)\b",
        text,
    ):
        return "avoid"
    ranked = relation_index.rank(vector)
    (best, score), (_, other) = list(ranked.items())[:2]
    if score >= 0.53 and score - other >= 0.035:
        return best
    return "clarify"


def mood_evidence(vectors):
    # Score the whole utterance and its clauses. A short occasion can carry
    # more information than the longer ordering question surrounding it.
    best = None
    for i, vector in enumerate(vectors):
        (label, score), (_, runner) = list(mood_index.rank(vector).items())[:2]
        margin = score - runner
        confidence = score - 0.02 * bool(i) + 0.5 * margin
        if best is None or confidence > best[0]:
            best = confidence, label, score, margin
    _, label, score, margin = best
    if (
        score >= 0.70
        or (score >= 0.59 and margin >= 0.035)
        or (score >= 0.48 and margin >= 0.12)
    ):
        return label
    return None


def dish_similarity(name):
    base = name.lower().split(" (")[0]
    return dish_index.rank(dish_index.matrix[dish_index.labels.index(base)])


@dataclass
class Meaning:
    text: str
    corrections: dict
    intent: str
    confidence: float
    mood: str | None
    scores: dict
    dialogue: str | None
    raw: str
    ingredients: list[str]
    relation: str | None
    beverage: bool


def interpret(text):
    normalized, changes = correct(text)
    # Normalize references and price/arrival phrases before the shared planner.
    for pattern, replacement in (
        (r"\b(?:pehl[aei]|pahl[aei]) wal[aei]\b", "first one"),
        (r"\b(?:dus|doos)r[aei] wal[aei]\b", "second one"),
        (r"\bteesr[aei] wal[aei]\b", "third one"),
        (r"\b(?:zyada |jyada )?(?:teekh[ai]|spicy|tikha) nahin?\b", "mild"),
        (r"\b(?:mild|kam teekha) aur (?=sast[ai]|jaldi)", "mild "),
        (r"\b(?:kitne ka|kitna hai|daam|kimat|keemat)\b", "price"),
        (r"\b(?:kitni der|kab tak)\b", "delivery time"),
        (r"\b(?:in|mein|me) kya hai\b", "ingredients"),
        (r"\b(?:sasti|saste)\b", "sasta"),
        (r"\b(?:dikhana|dikha do|dikhaao)\b", "dikhao"),
    ):
        normalized = re.sub(pattern, replacement, normalized)
    normalized = re.sub(r"\bdoodh\b", "milk", normalized)
    normalized = re.sub(
        rf"\bbina\s+({ALLERGEN.pattern})(?:\s+ke)?", r"without \1", normalized
    )
    normalized = re.sub(r"\b(?:teekhi|tikha|teekha)\b", "teekha", normalized)
    # Mask catalogue entities for intent classification: 'show dosa' vs 'add dosa'.
    action = re.sub(r"\b(?:[a-f0-9]{12}|d\d{4})\b", "", normalized)
    action = re.sub(
        r"\b(?:"
        + "|".join(sorted(set(" ".join(names).split()) - {"it", "veg", "egg"}))
        + r")\b",
        " ",
        action,
    )
    action = re.sub(
        r"\b(?:under|within|below|around|budget|upto|for)\s*(?=₹?\d{2,})|[₹\d±+\-/]+",
        " ",
        action,
    )
    action = " ".join(action.split()) or normalized
    parts = re.split(
        r"[!?.,;]+|\b(?:and|but|so|what|which|any ideas|any recommendations|want to|would like to)\b",
        normalized,
    )
    spans = list(
        dict.fromkeys(
            p.strip()
            for p in parts
            if len(p.split()) >= 2
            and p.strip() != normalized
            and not re.fullmatch(
                r"(?:can|should|could|would) (?:we|i) (?:eat|order|get|try)", p.strip()
            )
        )
    )[:4]
    ingredients = ALLERGEN.findall(normalized)
    masked = ALLERGEN.sub("ingredient", POSITION.sub("this dish", normalized)).replace(
        "’", "'"
    )
    views = encode([normalized, action, *spans] + ([masked] if ingredients else []))
    meaning, command = views[:2]
    relation = food_relation(masked, views[-1]) if ingredients else None
    intent, score = next(iter(intent_index.rank(command).items()))
    mood = mood_evidence([meaning, *views[2 : 2 + len(spans)]])
    # Generic praise can embed close to “something sweet” without a craving.
    if re.fullmatch(
        r"(?:i (?:want|need) )?(?:something|anything|some food) (?:nice|good|tasty|delicious)(?: please)?[.!? ]*",
        normalized.strip(),
    ):
        mood = None
    # Explicit food attributes take precedence over a competing signal like hunger.
    if re.search(
        r"\b(?:healthy|healthier|nutritious|halka|halki|light|lighter|gym|workout|low[- ]calorie|high[- ]protein)\b",
        normalized,
    ):
        mood = "fresh"
    elif re.search(
        r"\b(?:sweet tooth|sweet treat|something sweet|meetha)\b", normalized
    ):
        mood = "sweet"
    elif RAIN.search(normalized) and not RAIN_ENDED.search(normalized):
        mood = "rainy"
    elif re.search(r"\b(?:snack|snacks|munchies)\b", normalized):
        mood = "snack"
    elif re.search(
        r"\b(?:cold weather|sardi|garam khana)\b",
        normalized,
    ):
        mood = "comfort"
    elif re.search(
        r"\b(?:garmi|hot day|hot weather|summer heat|heating up outside)\b", normalized
    ):
        mood = "fresh"
    topic, similarity = next(iter(conversation_index.rank(meaning).items()))
    drink_score = drink_index.rank(meaning)["beverage"]
    beverage = bool(
        DRINK.search(normalized)
        or (
            drink_score >= 0.68
            and drink_score > max(mood_index.rank(meaning).values()) + 0.08
        )
    )
    return Meaning(
        normalized,
        changes,
        intent,
        score,
        mood,
        dish_index.rank(meaning),
        topic if similarity >= 0.61 else None,
        text,
        ingredients,
        relation,
        beverage,
    )
