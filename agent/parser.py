"""Offline rule-based parser for Anticipatory Commerce.

Turns a list of words received so far into:
- filters: dict with keys category, colour, size, brand, max_price, min_price
- is_incomplete: True if the trailing words look like an unfinished number,
  multi-word phrase, or an unresolved correction cue.
- category_candidates: tuple of candidate categories when a broad term like
  "shoe" / "shoes" is used without a specific category.
- typo_fixes: list of (raw_word, corrected_word) pairs via strict difflib matching.
- unknown_constraints: list of constraint-like tokens that were not understood.

Latest mention wins for every filter so mid-request corrections overwrite
earlier values.
"""
import difflib
import re

# Categories that do not have sizes in catalogue.csv
UNSIZED_CATEGORIES = {"backpacks", "caps", "headphones", "wallets", "watches"}
SHOE_CATEGORIES = ("running shoes", "sneakers")
FOOTWEAR_CATEGORIES = ("running shoes", "sneakers", "sandals")
FOOTWEAR_SIZES = {"6", "7", "8", "9", "10", "11"}
JEANS_SIZES = {"28", "30", "32", "34", "36"}
APPAREL_SIZES = {"XS", "S", "M", "L", "XL", "XXL"}

# Multi-word and single-word category mappings (checked longest first)
CATEGORY_PHRASES = {
    "running shoes": "running shoes",
    "running sneakers": "running shoes",
    "jogging shoes": "running shoes",
    "running shoe": "running shoes",
    "track pants": "track pants",
    "track pant": "track pants",
    "casual sneakers": "sneakers",
    "casual shoes": "sneakers",
    "casual shirt": "shirts",
    "casual shirts": "shirts",
    "hooded sweatshirt": "hoodies",
    "hooded sweatshirts": "hoodies",
    "bag pack": "backpacks",
    "bag packs": "backpacks",
    "wrist watch": "watches",
    "wrist watches": "watches",
    "pair of jeans": "jeans",
    "t shirt": "t-shirts",
    "t shirts": "t-shirts",
}

CATEGORY_WORDS = {
    "backpack": "backpacks",
    "backpacks": "backpacks",
    "rucksack": "backpacks",
    "rucksacks": "backpacks",
    "cap": "caps",
    "caps": "caps",
    "dress": "dresses",
    "dresses": "dresses",
    "headphone": "headphones",
    "headphones": "headphones",
    "headset": "headphones",
    "headsets": "headphones",
    "hoodie": "hoodies",
    "hoodies": "hoodies",
    "jacket": "jackets",
    "jackets": "jackets",
    "jeans": "jeans",
    "denim": "jeans",
    "denims": "jeans",
    "kurta": "kurtas",
    "kurtas": "kurtas",
    "runner": "running shoes",
    "runners": "running shoes",
    "sandal": "sandals",
    "sandals": "sandals",
    "slide": "sandals",
    "slides": "sandals",
    "floater": "sandals",
    "floaters": "sandals",
    "shirt": "shirts",
    "shirts": "shirts",
    "sneaker": "sneakers",
    "sneakers": "sneakers",
    "t-shirt": "t-shirts",
    "t-shirts": "t-shirts",
    "tshirt": "t-shirts",
    "tshirts": "t-shirts",
    "tee": "t-shirts",
    "tees": "t-shirts",
    "trackpant": "track pants",
    "trackpants": "track pants",
    "jogger": "track pants",
    "joggers": "track pants",
    "wallet": "wallets",
    "wallets": "wallets",
    "watch": "watches",
    "watches": "watches",
    "wristwatch": "watches",
    "wristwatches": "watches",
}

AMBIGUOUS_SHOE_WORDS = {"shoe", "shoes"}
AMBIGUOUS_FOOTWEAR_WORDS = {"footwear"}

# General words that map to a small set of reasonable categories
GENERAL_CATEGORY_WORDS = {
    "shoe": ("running shoes", "sneakers"),
    "shoes": ("running shoes", "sneakers"),
    "footwear": ("running shoes", "sneakers", "sandals"),
    "pant": ("jeans", "track pants"),
    "pants": ("jeans", "track pants"),
    "trouser": ("jeans", "track pants"),
    "trousers": ("jeans", "track pants"),
    "bottoms": ("jeans", "track pants"),
    "top": ("shirts", "t-shirts"),
    "tops": ("shirts", "t-shirts"),
    "outerwear": ("jackets", "hoodies"),
    "bag": ("backpacks",),
    "bags": ("backpacks",),
    "sweatshirt": ("hoodies",),
    "sweatshirts": ("hoodies",),
    "earphone": ("headphones",),
    "earphones": ("headphones",),
}

COLOUR_PHRASES = {
    "navy blue": "navy",
    "olive green": "olive",
}

COLOUR_WORDS = {
    "beige": "beige",
    "black": "black",
    "kaala": "black",
    "kala": "black",
    "blue": "blue",
    "neela": "blue",
    "nila": "blue",
    "brown": "brown",
    "bhura": "brown",
    "gold": "gold",
    "golden": "gold",
    "green": "green",
    "hara": "green",
    "grey": "grey",
    "gray": "grey",
    "maroon": "maroon",
    "navy": "navy",
    "olive": "olive",
    "pink": "pink",
    "gulabi": "pink",
    "red": "red",
    "laal": "red",
    "lal": "red",
    "silver": "silver",
    "tan": "tan",
    "white": "white",
    "safed": "white",
    "yellow": "yellow",
    "peela": "yellow",
    "pila": "yellow",
}

BRAND_PHRASES = {
    "kesar loom": "Kesar Loom",
}

BRAND_WORDS = {
    "audora": "Audora",
    "carrafel": "Carrafel",
    "horavo": "Horavo",
    "kudova": "Kudova",
    "ledgerly": "Ledgerly",
    "loomsy": "Loomsy",
    "mehrin": "Mehrin",
    "northweft": "Northweft",
    "pacevo": "Pacevo",
    "packwise": "Packwise",
    "sonquil": "Sonquil",
    "strydo": "Strydo",
    "tanaro": "Tanaro",
    "tikkra": "Tikkra",
    "urbanyx": "Urbanyx",
    "wavlo": "Wavlo",
    "zentrail": "Zentrail",
}

SIZE_PHRASES = {
    "extra small": "XS",
    "extra large": "XL",
    "double xl": "XXL",
}

SIZE_WORDS = {
    "xs": "XS",
    "s": "S",
    "small": "S",
    "m": "M",
    "medium": "M",
    "l": "L",
    "large": "L",
    "xl": "XL",
    "xxl": "XXL",
    "2xl": "XXL",
}

NUMERIC_SIZES = {"6", "7", "8", "9", "10", "11", "28", "30", "32", "34", "36"}

NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "ek": 1, "do": 2, "teen": 3, "chaar": 4, "paanch": 5, "chhah": 6,
    "saat": 7, "aath": 8, "nau": 9, "das": 10, "pandrah": 15, "satrah": 17,
    "dhai": 2.5,
}

SCALE_WORDS = {
    "hundred": 100,
    "sau": 100,
    "thousand": 1000,
    "hazaar": 1000,
}

MAX_BEFORE_CUES = {
    "under", "below", "within", "max", "maximum", "budget", "rs", "rs.",
}
MAX_TWO_WORD_CUES = {
    ("up", "to"), ("less", "than"), ("not", "more"), ("no", "more"),
    ("not", "over"), ("no", "over"),
}
MAX_THREE_WORD_CUES = {
    ("not", "more", "than"), ("no", "more", "than"),
}
MIN_BEFORE_CUES = {"over", "above", "min", "minimum"}
MIN_TWO_WORD_CUES = {("more", "than"), ("at", "least")}

MAX_AFTER_CUES = {"rupees", "tak"}
MAX_AFTER_TWO_WORD_CUES = {("se", "kam"), ("ke", "andar")}
MIN_AFTER_TWO_WORD_CUES = {("se", "upar"), ("se", "zyada"), ("se", "jyada")}

SIZE_CONTEXT_WORDS = {"size", "uk", "waist", "number"}

CORRECTION_THREE_WORD_CUES = {"change that to"}
CORRECTION_TWO_WORD_CUES = {
    "no no", "i mean", "i meant", "make that", "make it", "or rather", "change that",
}
CORRECTION_ONE_WORD_CUES = {
    "oops", "wait", "sorry", "actually", "nahi", "matlab", "rather",
}

INCOMPLETE_END_WORDS = {
    "extra", "double", "running", "jogging", "casual", "hooded", "track",
    "wrist", "bag", "pair", "size", "uk", "waist",
    "under", "below", "within", "max", "maximum", "budget", "rs", "rs.", "₹",
    "over", "above", "min", "minimum", "between", "least",
    "up", "less", "more", "than", "saadhe", "dhai",
    "oops", "wait", "sorry", "actually", "mean", "meant", "rather",
    "no", "nahi", "matlab", "um", "uh", "hmm", "and", "also", "aur",
    "change", "make", "i",
}

ALL_CATEGORIES = sorted(set(CATEGORY_WORDS.values()))

# Harmless conversational filler words (never treated as constraints or typos)
FILLER_WORDS = {
    "hi", "hello", "hey", "want", "need", "show", "find", "looking", "have",
    "make", "mean", "meant", "like", "from", "with", "for", "the", "this",
    "that", "week", "gift", "office", "wedding", "gym", "brother", "dad",
    "sister", "mother", "mom", "friend", "please", "thanks", "thank", "sorry",
    "wait", "oops", "actually", "only", "very", "good", "nice", "cool",
    "flashy", "nothing", "something", "anything", "brand", "colour", "color",
    "size", "budget", "under", "below", "within", "above", "over", "between",
    "more", "less", "than", "not", "yes", "no", "sure", "just", "also",
    "rather", "change", "thing", "chahiye", "dikhao", "milega", "bhaiya",
    "mujhe", "mere", "liye", "aapke", "paas", "kya", "hai", "aur", "haan",
    "baat", "nahi", "matlab", "wala", "rupees", "number", "pair", "casual",
    "running", "jogging", "hooded", "track", "wrist", "extra", "double",
    "other", "in", "by", "of", "on", "at", "to", "a", "an", "is", "are",
    "do", "you", "me", "i", "it", "if", "can", "get", "one", "my", "its",
    "it's", "i'm", "i'd", "um", "uh", "hmm", "has", "be", "as", "and", "or",
    "too", "any", "oh", "ka", "ke", "ki", "me", "mein", "na", "wali", "wale",
    "chahie", "batao", "dikha", "dena", "kuch", "koi", "rang", "rs",
}

# Filter cue words (not values themselves, but signal a filter)
CUE_WORDS = (
    MAX_BEFORE_CUES
    | MIN_BEFORE_CUES
    | MAX_AFTER_CUES
    | SIZE_CONTEXT_WORDS
    | CORRECTION_ONE_WORD_CUES
    | set(SCALE_WORDS)
    | {"up", "less", "more", "than", "not", "no", "between", "at", "least",
       "se", "kam", "ke", "andar", "upar", "zyada", "jyada", "tak", "make",
       "change", "or", "rather", "mean", "meant", "i", "that", "it", "to",
       "rs", "rs.", "₹"}
)

# Keep backward-compatible alias
SAFE_NON_TYPO_WORDS = FILLER_WORDS | CUE_WORDS

TYPO_VOCAB = sorted(
    set(COLOUR_WORDS)
    | set(BRAND_WORDS)
    | set(CATEGORY_WORDS)
    | set(GENERAL_CATEGORY_WORDS)
)


def clean_token(raw):
    """Lowercase and strip surrounding punctuation while keeping ₹, decimal points, and hyphens."""
    return raw.lower().strip(".,!?;:\"'()[]{}")


def _is_skippable_noise(tok):
    """True if `tok` is not a known filter value, cue, preposition, or correction cue."""
    return (
        tok not in NUMBER_WORDS
        and tok not in SCALE_WORDS
        and tok not in COLOUR_WORDS
        and tok not in BRAND_WORDS
        and tok not in CATEGORY_WORDS
        and tok not in GENERAL_CATEGORY_WORDS
        and tok not in SIZE_WORDS
        and tok not in CORRECTION_ONE_WORD_CUES
        and tok not in SIZE_CONTEXT_WORDS
        and tok not in MAX_BEFORE_CUES
        and tok not in MIN_BEFORE_CUES
        and tok not in {"in", "by", "from", "with", "for", "of", "and", "or", "to", "under", "below", "within", "up", "less", "not", "no", "between", "at", "more", "than", "over", "above"}
        and not tok.isdigit()
    )


def _has_subseq(window, target):
    """True if `target` tuple appears in `window` skipping at most 1 noise token."""
    m = len(target)
    if len(window) < m:
        return False
    for start in range(len(window) - m + 1):
        # Exact match
        if tuple(window[start : start + m]) == target:
            return True
    if len(window) >= m + 1:
        for start in range(len(window) - m):
            sub = window[start : start + m + 1]
            for skip in range(1, m):
                if tuple(sub[:skip] + sub[skip + 1 :]) == target and _is_skippable_noise(sub[skip]):
                    return True
    return False


def _parse_number_span(tokens, start, skipped_out=None):
    """Try to parse a number (digits, 1.5k, or English/Hindi words) starting at `start`.

    Skips up to 1 noise token inside a multi-word number (e.g. "one <unk> thousand").
    Returns (value, next_index, is_number_unfinished) or (None, start, False).
    """
    n = len(tokens)
    if start >= n:
        return None, start, False

    tok = tokens[start]
    if tok.startswith("₹"):
        tok = tok[1:]
    if tok.startswith("rs."):
        tok = tok[3:]

    no_comma = tok.replace(",", "")
    m_k = re.fullmatch(r"(\d+(?:\.\d+)?)k", no_comma)
    if m_k:
        return int(round(float(m_k.group(1)) * 1000)), start + 1, False
    if re.fullmatch(r"\d+", no_comma):
        val = int(no_comma)
        if start + 1 < n and tokens[start + 1] in SCALE_WORDS:
            val *= SCALE_WORDS[tokens[start + 1]]
            return val, start + 2, False
        if (
            start + 2 < n
            and _is_skippable_noise(tokens[start + 1])
            and tokens[start + 2] in SCALE_WORDS
        ):
            if skipped_out is not None and tokens[start + 1] not in SAFE_NON_TYPO_WORDS:
                skipped_out.append(tokens[start + 1])
            val *= SCALE_WORDS[tokens[start + 2]]
            return val, start + 3, False
        return val, start + 1, False

    i = start
    total = 0.0
    current = 0.0
    consumed = False
    half_prefix = False
    skipped = 0

    if i < n and tokens[i] == "saadhe":
        half_prefix = True
        i += 1
        if i >= n:
            return None, start, True

    while i < n:
        w = tokens[i]
        if w in NUMBER_WORDS:
            val = NUMBER_WORDS[w]
            if half_prefix:
                val = val + 0.5
                half_prefix = False
            current += val
            consumed = True
            i += 1
        elif w in SCALE_WORDS and consumed:
            current *= SCALE_WORDS[w]
            total += current
            current = 0.0
            i += 1
        elif (
            consumed
            and skipped < 1
            and i + 1 < n
            and _is_skippable_noise(w)
            and (tokens[i + 1] in NUMBER_WORDS or tokens[i + 1] in SCALE_WORDS)
        ):
            if skipped_out is not None and w not in SAFE_NON_TYPO_WORDS:
                skipped_out.append(w)
            skipped += 1
            i += 1
        else:
            break

    if not consumed:
        return None, start, False

    final_val = int(round(total + current))
    unfinished = (i == n) and (tokens[i - 1] in NUMBER_WORDS)
    return final_val, i, unfinished


def parse_words(
    words,
    enable_correction_lock=True,
    enable_numword_size_fix=True,
    return_candidates=False,
    return_meta=False,
):
    """Parse a list of raw words into filters, completeness, and optional metadata."""
    tokens = [clean_token(w) for w in words]
    tokens = [t for t in tokens if t]

    filters = {
        "category": None,
        "colour": None,
        "size": None,
        "brand": None,
        "max_price": None,
        "min_price": None,
    }
    category_candidates = ()
    typo_fixes = []
    unknown_constraints = []
    is_incomplete = False
    pending_correction = False
    n = len(tokens)
    i = 0

    while i < n:
        # 0. Check correction cues
        if i + 2 < n and f"{tokens[i]} {tokens[i+1]} {tokens[i+2]}" in CORRECTION_THREE_WORD_CUES:
            pending_correction = True
            i += 3
            continue
        if i + 1 < n and f"{tokens[i]} {tokens[i+1]}" in CORRECTION_TWO_WORD_CUES:
            pending_correction = True
            i += 2
            continue
        if tokens[i] in CORRECTION_ONE_WORD_CUES:
            pending_correction = True
            i += 1
            continue

        # 1. Three-word category phrases
        if i + 2 < n:
            p3 = f"{tokens[i]} {tokens[i+1]} {tokens[i+2]}"
            if p3 in CATEGORY_PHRASES:
                filters["category"] = CATEGORY_PHRASES[p3]
                category_candidates = ()
                pending_correction = False
                i += 3
                continue

        # 2. Two-word phrases
        if i + 1 < n:
            p2 = f"{tokens[i]} {tokens[i+1]}"
            if p2 in CATEGORY_PHRASES:
                filters["category"] = CATEGORY_PHRASES[p2]
                category_candidates = ()
                pending_correction = False
                i += 2
                continue
            if p2 in COLOUR_PHRASES:
                filters["colour"] = COLOUR_PHRASES[p2]
                pending_correction = False
                i += 2
                continue
            if p2 in BRAND_PHRASES:
                filters["brand"] = BRAND_PHRASES[p2]
                pending_correction = False
                i += 2
                continue
            if p2 in SIZE_PHRASES:
                filters["size"] = SIZE_PHRASES[p2]
                pending_correction = False
                i += 2
                continue
        if i + 2 < n and tokens[i] in {"navy", "olive"} and _is_skippable_noise(tokens[i + 1]):
            p_skip = f"{tokens[i]} {tokens[i+2]}"
            if p_skip in COLOUR_PHRASES:
                if tokens[i + 1] not in SAFE_NON_TYPO_WORDS:
                    unknown_constraints.append(tokens[i + 1])
                filters["colour"] = COLOUR_PHRASES[p_skip]
                pending_correction = False
                i += 3
                continue

        tok = tokens[i]

        # 3. Price range: "between X and Y"
        if tok == "between":
            lo, nxt_i, unfin1 = _parse_number_span(tokens, i + 1)
            if lo is not None and not unfin1 and nxt_i < n and tokens[nxt_i] in {"and", "to", "-"}:
                hi, nxt_i2, unfin2 = _parse_number_span(tokens, nxt_i + 1)
                if hi is not None and not unfin2:
                    filters["min_price"] = min(lo, hi)
                    filters["max_price"] = max(lo, hi)
                    pending_correction = False
                    i = nxt_i2
                    continue
            is_incomplete = True
            i += 1
            continue

        # 4. Size context: store ANY number after size/uk/waist/number (even e.g. 12)
        if tok in SIZE_CONTEXT_WORDS and i + 1 < n:
            nxt = tokens[i + 1]
            if nxt in SIZE_WORDS:
                filters["size"] = SIZE_WORDS[nxt]
                pending_correction = False
                i += 2
                continue
            if i + 2 < n and f"{nxt} {tokens[i+2]}" in SIZE_PHRASES:
                filters["size"] = SIZE_PHRASES[f"{nxt} {tokens[i+2]}"]
                pending_correction = False
                i += 3
                continue
            val, nxt_i, _ = _parse_number_span(tokens, i + 1, skipped_out=unknown_constraints)
            if val is not None:
                filters["size"] = str(val)
                pending_correction = False
                i = nxt_i
                continue
            # Skip up to 1 noise word inside "size <unk> 11" / "size <unk> M"
            if i + 2 < n and _is_skippable_noise(nxt):
                nxt2 = tokens[i + 2]
                if nxt2 in SIZE_WORDS:
                    if nxt not in SAFE_NON_TYPO_WORDS:
                        unknown_constraints.append(nxt)
                    filters["size"] = SIZE_WORDS[nxt2]
                    pending_correction = False
                    i += 3
                    continue
                val2, nxt_i2, _ = _parse_number_span(tokens, i + 2, skipped_out=unknown_constraints)
                if val2 is not None and val2 < 100:
                    if nxt not in SAFE_NON_TYPO_WORDS:
                        unknown_constraints.append(nxt)
                    filters["size"] = str(val2)
                    pending_correction = False
                    i = nxt_i2
                    continue
            # Only flag unknown size if it's not a known category/colour/brand/filler
            # or the start of a 2-word category phrase (e.g. "M size t shirt")
            next_two = f"{nxt} {tokens[i + 2]}" if i + 2 < n else ""
            if (
                nxt not in SAFE_NON_TYPO_WORDS
                and nxt not in CATEGORY_WORDS
                and nxt not in GENERAL_CATEGORY_WORDS
                and nxt not in COLOUR_WORDS
                and nxt not in BRAND_WORDS
                and next_two not in CATEGORY_PHRASES
                and nxt not in {"in", "by", "from", "with", "for", "of", "and", "or", "to"}
            ):
                unknown_constraints.append(nxt)

        # 5. Single-word specific category, general category, colour, brand, named size
        if tok in CATEGORY_WORDS:
            filters["category"] = CATEGORY_WORDS[tok]
            category_candidates = ()
            pending_correction = False
            i += 1
            continue
        if tok in GENERAL_CATEGORY_WORDS:
            if (
                tok == "top"
                and i + 1 < n
                and tokens[i + 1]
                in {"quality", "brand", "brands", "rated", "pick", "picks", "choice", "selling", "notch", "tier", "class", "model", "seller"}
            ):
                i += 1
                continue
            cands = GENERAL_CATEGORY_WORDS[tok]
            if len(cands) == 1:
                filters["category"] = cands[0]
                category_candidates = ()
            else:
                filters["category"] = None
                category_candidates = cands
            pending_correction = False
            i += 1
            continue
        if tok in COLOUR_WORDS:
            filters["colour"] = COLOUR_WORDS[tok]
            pending_correction = False
            i += 1
            continue
        if tok in BRAND_WORDS:
            filters["brand"] = BRAND_WORDS[tok]
            pending_correction = False
            i += 1
            continue
        if tok in SIZE_WORDS:
            filters["size"] = SIZE_WORDS[tok]
            pending_correction = False
            i += 1
            continue

        # 6. Numeric size, price range ("2000 se 4000 tak"), min_price, or max_price
        val, nxt_i, num_unfinished = _parse_number_span(tokens, i, skipped_out=unknown_constraints)
        if val is not None:
            after_tok = tokens[nxt_i] if nxt_i < n else ""
            prev1 = tokens[i - 1] if i >= 1 else ""
            if (
                after_tok in SIZE_CONTEXT_WORDS
                and val < 100
                and not tokens[i].endswith("k")
                and not tokens[i].startswith(("₹", "rs"))
                and prev1 not in MAX_BEFORE_CUES
                and prev1 not in MIN_BEFORE_CUES
            ):
                filters["size"] = str(val)
                pending_correction = False
                i = nxt_i + 1
                continue

            if after_tok == "se" and nxt_i + 1 < n:
                hi, nxt_i2, unfin2 = _parse_number_span(tokens, nxt_i + 1, skipped_out=unknown_constraints)
                if hi is not None:
                    if unfin2:
                        is_incomplete = True
                    else:
                        filters["min_price"] = min(val, hi)
                        filters["max_price"] = max(val, hi)
                        pending_correction = False
                    if nxt_i2 < n and tokens[nxt_i2] == "tak":
                        nxt_i2 += 1
                    i = nxt_i2
                    continue

            prev_win = tokens[max(0, i - 4) : i]
            after2 = (tokens[nxt_i], tokens[nxt_i + 1]) if nxt_i + 1 < n else ("", "")

            is_negated_max = any(
                _has_subseq(prev_win, pat)
                for pat in (
                    ("not", "more", "than"),
                    ("no", "more", "than"),
                    ("not", "over"),
                    ("no", "over"),
                )
            )
            is_min_cue = (not is_negated_max) and (
                prev1 in MIN_BEFORE_CUES
                or any(_has_subseq(prev_win, pat) for pat in MIN_TWO_WORD_CUES)
                or after2 in MIN_AFTER_TWO_WORD_CUES
            )
            is_k_amount = bool(re.fullmatch(r"(?:₹|rs\.?)?\d+(?:\.\d+)?k", tokens[i]))
            is_max_cue = (
                is_negated_max
                or prev1 in MAX_BEFORE_CUES
                or any(_has_subseq(prev_win, pat) for pat in (("up", "to"), ("less", "than")))
                or tokens[i].startswith("₹")
                or tokens[i].startswith("rs")
                or is_k_amount
                or after_tok in MAX_AFTER_CUES
                or after2 in MAX_AFTER_TWO_WORD_CUES
                or val >= 100
            )

            # Fix 2: ignore budgets below 50 unless written with k
            plausible_budget = is_k_amount or val >= 50

            if is_min_cue and plausible_budget:
                if num_unfinished:
                    is_incomplete = True
                else:
                    filters["min_price"] = val
                    pending_correction = False
                i = nxt_i
                continue

            if is_max_cue and plausible_budget:
                if num_unfinished:
                    is_incomplete = True
                else:
                    filters["max_price"] = val
                    pending_correction = False
                i = nxt_i
                continue

            if (
                enable_numword_size_fix
                and pending_correction
                and filters["size"] is not None
            ):
                filters["size"] = str(val)
                pending_correction = False
                i = nxt_i
                continue

            if tok.isdigit():
                unknown_constraints.append(tok)
            i = nxt_i
            continue

        # 7. Classify any remaining token: typo-correctable value, filler/cue, or unknown
        if tok not in SAFE_NON_TYPO_WORDS:
            if len(tok) >= 4 and tok.isalpha():
                matches = difflib.get_close_matches(tok, TYPO_VOCAB, n=1, cutoff=0.80)
                if matches:
                    best = matches[0]
                    typo_fixes.append((tok, best))
                    pending_correction = False
                    if best in COLOUR_WORDS:
                        filters["colour"] = COLOUR_WORDS[best]
                    elif best in BRAND_WORDS:
                        filters["brand"] = BRAND_WORDS[best]
                    elif best in CATEGORY_WORDS:
                        filters["category"] = CATEGORY_WORDS[best]
                        category_candidates = ()
                    elif best in GENERAL_CATEGORY_WORDS:
                        cands = GENERAL_CATEGORY_WORDS[best]
                        if len(cands) == 1:
                            filters["category"] = cands[0]
                            category_candidates = ()
                        else:
                            filters["category"] = None
                            category_candidates = cands
                    i += 1
                    continue
            unknown_constraints.append(tok)

        i += 1

    if enable_correction_lock and pending_correction:
        is_incomplete = True

    if tokens:
        last = tokens[-1]
        if last in INCOMPLETE_END_WORDS:
            is_incomplete = True
        if len(tokens) >= 2 and f"{tokens[-2]} {last}" in {
            "make that", "make it", "i mean", "i meant", "or rather",
            "no no", "not more", "up to", "less than", "change that",
            "more than", "at least", "not over", "no over",
        }:
            is_incomplete = True
        if len(tokens) >= 3 and f"{tokens[-3]} {tokens[-2]} {last}" in {
            "change that to", "not more than", "no more than",
        }:
            is_incomplete = True

    if return_meta:
        return filters, is_incomplete, category_candidates, typo_fixes, unknown_constraints
    if return_candidates:
        return filters, is_incomplete, category_candidates
    return filters, is_incomplete
