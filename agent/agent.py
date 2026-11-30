"""Anticipatory shopping agent.

Usage:
    python evaluate.py --agent agent/agent.py
"""
from parser import (
    ALL_CATEGORIES,
    APPAREL_SIZES,
    FOOTWEAR_CATEGORIES,
    FOOTWEAR_SIZES,
    JEANS_SIZES,
    SHOE_CATEGORIES,
    UNSIZED_CATEGORIES,
    clean_token,
    parse_words,
)

# Easy-to-change settings
WAIT_WORDS = 2                 # Words with no filter change before committing
CONFIDENCE_THRESHOLD = 0.75    # Minimum confidence (0 to 1) required to commit
MAX_SEARCHES_PER_REQUEST = 6   # Maximum total searches allowed per request (including alternatives)

APPAREL_ORDER = ["XS", "S", "M", "L", "XL", "XXL"]


class Agent:
    def __init__(
        self,
        tools,
        wait_words=WAIT_WORDS,
        threshold=CONFIDENCE_THRESHOLD,
        max_searches=MAX_SEARCHES_PER_REQUEST,
        enable_correction_lock=True,
        enable_numword_size_fix=True,
        enable_search_reduction=True,
    ):
        self.tools = tools
        self.wait_words = wait_words
        self.threshold = threshold
        self.max_searches = max_searches
        self.enable_correction_lock = enable_correction_lock
        self.enable_numword_size_fix = enable_numword_size_fix
        self.enable_search_reduction = enable_search_reduction

    def start(self, request_id):
        self.words = []
        self.last_state = None
        self.last_hits = []
        self.search_cache = {}
        self.searches_used = 0
        self.stable_count = 0
        self.committed_id = None
        self.status = "waiting"
        self.no_match_reason = ""
        self.follow_up_question = ""
        self.alternatives = []
        self.typo_fixes = []
        self.unknown_constraints = []

    def _active_filters(self, parsed):
        return {k: v for k, v in parsed.items() if v is not None}

    def _filter_key(self, active):
        return tuple(sorted(active.items()))

    def _build_query(self):
        return " ".join(clean_token(w) for w in self.words if clean_token(w))

    def _cached_search(self, query, active, k=2, reserve_for_finish=0):
        """Run tools.search at most once per distinct filter set, strictly within max_searches."""
        key = self._filter_key(active)
        if key in self.search_cache:
            return self.search_cache[key]
        if self.searches_used >= max(1, self.max_searches - reserve_for_finish):
            return []
        self.searches_used += 1
        hits = self.tools.search(query, active, k=k)
        self.search_cache[key] = hits
        return hits

    def _search_with_candidates(
        self, query, active, candidates, k=2, reserve_for_finish=0, fetch_k=None
    ):
        """Search exact category, or search each candidate category and merge hits."""
        per_call_k = fetch_k if fetch_k is not None else k
        if not candidates or active.get("category") is not None:
            return self._cached_search(
                query, active, k=per_call_k, reserve_for_finish=reserve_for_finish
            )[:k]

        merged = {}
        for cat in candidates:
            sub = dict(active, category=cat)
            for p in self._cached_search(
                query, sub, k=per_call_k, reserve_for_finish=reserve_for_finish
            ):
                merged[p["product_id"]] = p
        hits = list(merged.values())
        hits.sort(key=lambda p: (-p.get("score", 0), p["price"]))
        return hits[:k]

    def _confidence(self, parsed, is_incomplete, candidates, unknown_constraints):
        """Score from 0.0 to 1.0 based on how complete the parsed filters are."""
        if is_incomplete or unknown_constraints:
            return 0.0

        cat = parsed.get("category")
        has_cat = (cat is not None) or bool(candidates)
        if not has_cat:
            return 0.0

        score = 0.30
        if parsed.get("colour") is not None:
            score += 0.20
        if parsed.get("brand") is not None:
            score += 0.20
        if cat in UNSIZED_CATEGORIES or parsed.get("size") is not None:
            score += 0.20
        if parsed.get("max_price") is not None or parsed.get("min_price") is not None:
            score += 0.10

        if cat not in UNSIZED_CATEGORIES and parsed.get("size") is None:
            score = min(score, 0.60)

        return round(score, 2)

    def _size_range_message(self, active, candidates):
        """Return a specific message if the requested size is invalid for the category/type."""
        sz = active.get("size")
        if not sz:
            return None
        cat = active.get("category")
        if cat in FOOTWEAR_CATEGORIES or candidates == SHOE_CATEGORIES or candidates == FOOTWEAR_CATEGORIES:
            if sz not in FOOTWEAR_SIZES:
                if candidates == SHOE_CATEGORIES:
                    return f"size {sz} is not available; sizes for running shoes and sneakers are 6 to 11"
                return f"size {sz} is not available; footwear sizes are 6 to 11"
        elif cat == "jeans":
            if sz not in JEANS_SIZES:
                return f"size {sz} is not available; jeans waist sizes are 28 to 36"
        elif cat in UNSIZED_CATEGORIES:
            return f"size {sz} is not applicable; this item is one-size only"
        elif candidates and set(candidates) == {"jeans", "track pants"}:
            if sz not in JEANS_SIZES and sz not in APPAREL_SIZES:
                return f"size {sz} is not available; jeans sizes are 28 to 36 and track pants are XS to XXL"
        elif cat is not None or candidates:
            if sz not in APPAREL_SIZES:
                return f"size {sz} is not available; apparel sizes are XS to XXL"
        return None

    def _size_distance(self, prod_size, req_size):
        """Distance between product size and requested size (smaller is closer)."""
        if not req_size or not prod_size:
            return 0
        if prod_size == req_size:
            return 0
        if prod_size.isdigit() and req_size.isdigit():
            return abs(int(prod_size) - int(req_size))
        if prod_size in APPAREL_ORDER and req_size in APPAREL_ORDER:
            return abs(APPAREL_ORDER.index(prod_size) - APPAREL_ORDER.index(req_size))
        return 99

    def _describe_diffs(self, product, active):
        """List every filter that differs between `product` and the requested `active` filters."""
        diffs = []
        if active.get("brand") and product["brand"].lower() != active["brand"].lower():
            diffs.append(f"brand: {product['brand']} instead of {active['brand']}")
        if active.get("colour") and product["colour"].lower() != active["colour"].lower():
            diffs.append(f"colour: {product['colour']} instead of {active['colour']}")
        if active.get("max_price") is not None and product["price"] > active["max_price"]:
            diffs.append(f"Rs. {product['price'] - active['max_price']} over budget")
        if active.get("min_price") is not None and product["price"] < active["min_price"]:
            diffs.append(f"Rs. {active['min_price'] - product['price']} under minimum")
        if active.get("size") and product["size"].lower() != active["size"].lower():
            diffs.append(f"different size, may not fit ({product['size']} instead of {active['size']})")
        return diffs

    def _build_no_match_alternatives(self, query, active, candidates):
        """Find up to 3 different alternative products without ever changing category."""
        size_msg = self._size_range_message(active, candidates)

        # If size is invalid for the category, skip plans that keep the invalid size.
        if size_msg:
            relax_plans = [
                ("size",),
                ("size", "brand"),
                ("size", "colour"),
                ("size", "max_price", "min_price"),
            ]
        else:
            relax_plans = [
                ("brand",),
                ("colour",),
                ("max_price", "min_price"),
                ("brand", "colour"),
                ("brand", "max_price", "min_price"),
                ("colour", "max_price", "min_price"),
                ("size",),
                ("size", "brand"),
                ("size", "colour"),
                ("size", "max_price", "min_price"),
            ]

        seen_models = set()
        alts = []
        first_relax_drops = None
        req_size = active.get("size")

        for drops in relax_plans:
            if not any(d in active for d in drops):
                continue
            trial = dict(active)
            for d in drops:
                trial.pop(d, None)
            # Fetch up to 30 hits per search call so we can pick nearest size and distinct models
            hits = self._search_with_candidates(
                query, trial, candidates, k=90, fetch_k=30
            )
            if hits and first_relax_drops is None:
                first_relax_drops = drops
            # Sort nearest size first, then best keyword match and lowest price
            hits.sort(
                key=lambda p: (
                    self._size_distance(p.get("size", ""), req_size),
                    -p.get("score", 0),
                    p["price"],
                )
            )
            for p in hits:
                model_key = (p["title"], p["brand"], p["colour"])
                if model_key in seen_models:
                    continue
                seen_models.add(model_key)
                diffs = self._describe_diffs(p, active)
                alts.append({"product": p, "diffs": diffs})
                if len(alts) >= 3:
                    break
            if len(alts) >= 3:
                break

        if size_msg:
            reason = size_msg
        elif not alts:
            reason = "No matching products exist in this category; please tell me which filter (colour, brand, size, or budget) you would like to change."
        elif first_relax_drops and "brand" in first_relax_drops and "colour" not in first_relax_drops and "size" not in first_relax_drops:
            avail_brands = sorted({a["product"]["brand"] for a in alts})
            reason = f"Brand {active['brand']} has no exact match here; available brands include: {', '.join(avail_brands)}."
        elif first_relax_drops and "colour" in first_relax_drops and "brand" not in first_relax_drops and "size" not in first_relax_drops:
            avail_cols = sorted({a["product"]["colour"] for a in alts})
            reason = f"Colour {active['colour']} is not available here; available colours include: {', '.join(avail_cols)}."
        elif first_relax_drops and ("max_price" in first_relax_drops or "min_price" in first_relax_drops):
            min_p = min(a["product"]["price"] for a in alts)
            reason = f"No exact match within your budget; closest options start at Rs. {min_p}."
        elif first_relax_drops and "size" in first_relax_drops:
            avail_sizes = sorted({a["product"]["size"] for a in alts if a["product"]["size"]})
            reason = f"Size {active['size']} is not available here; available sizes include: {', '.join(avail_sizes)}."
        else:
            reason = "No single product matches all of your filters together."

        return reason, alts

    def observe(self, word):
        self.words.append(word)
        parsed, is_incomplete, candidates, typo_fixes, unknown_constraints = parse_words(
            self.words,
            enable_correction_lock=self.enable_correction_lock,
            enable_numword_size_fix=self.enable_numword_size_fix,
            return_meta=True,
        )
        self.typo_fixes = typo_fixes
        self.unknown_constraints = unknown_constraints

        active = self._active_filters(parsed)
        state = (self._filter_key(active), candidates, tuple(unknown_constraints))

        if state != self.last_state:
            self.last_state = state
            self.stable_count = 0
            if not self.enable_search_reduction and (active or candidates):
                self.last_hits = self._search_with_candidates(
                    self._build_query(), active, candidates, k=2
                )
        else:
            self.stable_count += 1

        conf = self._confidence(parsed, is_incomplete, candidates, unknown_constraints)
        out = {"filters": parsed, "confidence": conf}

        has_cat = (parsed.get("category") is not None) or bool(candidates)
        can_try_commit = (
            self.committed_id is None
            and has_cat
            and not unknown_constraints
            and conf >= self.threshold
            and self.stable_count >= self.wait_words
        )
        if can_try_commit:
            if self.enable_search_reduction:
                self.last_hits = self._search_with_candidates(
                    self._build_query(), active, candidates, k=2, reserve_for_finish=1
                )
            if len(self.last_hits) == 1:
                self.committed_id = self.last_hits[0]["product_id"]
                self.status = "exact match"
                out["commit"] = self.committed_id

        return out

    def _most_useful_question(self, active, candidates):
        """Ask for the most useful missing detail when several products match."""
        cat = active.get("category")
        is_unsized = cat in UNSIZED_CATEGORIES
        if not is_unsized and active.get("size") is None:
            return "What size are you looking for?"
        if active.get("brand") is None:
            return "Which brand do you prefer?"
        if active.get("colour") is None:
            return "Which colour do you prefer?"
        if active.get("max_price") is None and active.get("min_price") is None:
            return "Do you have a budget in mind?"
        if cat is None and candidates:
            if len(candidates) == 2:
                return f"Do you want {candidates[0]} or {candidates[1]}?"
            return f"Do you want {', '.join(candidates[:-1])}, or {candidates[-1]}?"
        return "Could you add one more detail to narrow this down?"

    def finish(self):
        """Re-read the full request, set one of the 4 statuses, and return a product_id."""
        parsed, _, candidates, typo_fixes, unknown_constraints = parse_words(
            self.words,
            enable_correction_lock=False,
            enable_numword_size_fix=self.enable_numword_size_fix,
            return_meta=True,
        )
        self.typo_fixes = typo_fixes
        self.unknown_constraints = unknown_constraints
        self.follow_up_question = ""
        active = self._active_filters(parsed)
        query = self._build_query()

        has_cat = (parsed.get("category") is not None) or bool(candidates)

        # 4. "not understood": no category, or any unknown word that may matter
        if not has_cat or unknown_constraints:
            self.status = "not understood"
            self.alternatives = []
            cats_list = ", ".join(ALL_CATEGORIES)
            if unknown_constraints and not has_cat:
                self.no_match_reason = (
                    f"not understood: {', '.join(unknown_constraints)}. "
                    f"We do not sell that; available categories: {cats_list}"
                )
            elif unknown_constraints:
                self.no_match_reason = (
                    f"not understood: {', '.join(unknown_constraints)}. "
                    "Please clarify or rephrase."
                )
            else:
                self.no_match_reason = (
                    f"no product category recognised; available categories: {cats_list}"
                )
            # Always return a product_id for evaluate.py when possible, keeping status/alternatives empty
            hits = self._search_with_candidates(query, active, candidates, k=1)
            if hits:
                return hits[0]["product_id"]
            if has_cat:
                _, fallback_alts = self._build_no_match_alternatives(query, active, candidates)
                if fallback_alts:
                    return fallback_alts[0]["product"]["product_id"]
            trial = dict(active)
            for drop in ("min_price", "max_price", "size", "brand", "colour", "category"):
                trial.pop(drop, None)
                hits = self._cached_search(query, trial, k=1)
                if hits:
                    return hits[0]["product_id"]
            return None

        # Exact-match lookup (k=2 so we distinguish 1 match vs several matches)
        size_msg = self._size_range_message(active, candidates)
        hits = [] if size_msg else self._search_with_candidates(query, active, candidates, k=2)

        # 1. "exact match"
        if len(hits) == 1:
            self.status = "exact match"
            self.no_match_reason = ""
            self.alternatives = []
            return hits[0]["product_id"]

        # 2. "several matches"
        if len(hits) > 1:
            self.status = "several matches"
            self.no_match_reason = ""
            self.follow_up_question = self._most_useful_question(active, candidates)
            self.alternatives = []
            return hits[0]["product_id"]

        # 3. "no exact match"
        self.status = "no exact match"
        self.no_match_reason, self.alternatives = self._build_no_match_alternatives(
            query, active, candidates
        )
        if self.alternatives:
            return self.alternatives[0]["product"]["product_id"]
        return None
