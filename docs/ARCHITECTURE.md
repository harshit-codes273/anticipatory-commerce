# Anticipatory Commerce — Architecture

An offline, rule-based Python shopping agent (`agent/agent.py`, `agent/parser.py`) using only the Python standard library.

## 1. Word-by-Word Flow
1. **`start(request_id)`** resets `words`, `last_state`, `last_hits`, `search_cache`, `searches_used`, `stable_count`, `committed_id`, and status metadata.
2. **`observe(word)`** appends `word` and calls `parse_words(self.words, ...)` to re-parse the prefix so far.
3. **`finish()`** re-parses the full `self.words` list with correction-lock disabled, verifies the final match, sets the final status (`"exact match"`, `"several matches"`, `"no exact match"`, or `"not understood"`), and returns a `product_id` for `evaluate.py`.

## 2. Parser (`agent/parser.py`)
- **4-class token classification:** Every cleaned token is classified into a **filter value** (category, colour, brand, size, min/max price, or `difflib` typo match at `cutoff=0.80`), **filter cue** (size, budget, range, correction, scale, currency), **harmless filler word** (`FILLER_WORDS`), or **unknown** (`unknown_constraints`).
- **Phrase & synonym matching:** Scans left-to-right (3-word → 2-word → 1-word) with `CATEGORY_PHRASES`, `CATEGORY_WORDS`, `GENERAL_CATEGORY_WORDS` (e.g. `shoes` → `running shoes` / `sneakers`, `pants` → `jeans` / `track pants`, `top` → `shirts` / `t-shirts` only when not used as an adjective like `top quality`), `COLOUR_PHRASES`/`COLOUR_WORDS` (including `kaala`, `gulabi`, `laal`, `bhura`), `BRAND_PHRASES`/`BRAND_WORDS`, and `SIZE_PHRASES`/`SIZE_WORDS`.
- **Numbers, ranges, and `min_price`:** Parses digits, `k`-shorthand (`\d+(?:\.\d+)?k` only), English number words, and Hindi number words (`pandrah sau`, `dhai hazaar`, `saadhe teen hazaar`). Supports `min_price` (`over`, `above`, `more than`, `at least`, `se upar`, `se zyada`), negated max (`not more than`, `no more than`, `not over`), and ranges (`between X and Y`, `X se Y tak`). Budgets `< 50` without `k` are ignored.
- **Noise tolerance:** Skips up to 1 non-value/non-cue token inside multi-word numbers, `size` phrases, price cues, and `navy blue`/`olive green`.

## 3. Confidence Score (`_confidence`)
Computed on `[0.0, 1.0]` from the current parsed state:
- `+0.30` if a category (or candidate category group) is known; otherwise `0.0`.
- `+0.20` for `colour`, `+0.20` for `brand`, `+0.20` for `size` (or unsized category), `+0.10` for `max_price` or `min_price`.
- Capped at `0.60` if a sized category is still missing `size`.
- Forced to `0.0` if `is_incomplete` is True (unfinished number/phrase, trailing `"I"`, or unresolved correction cue) or `unknown_constraints` is non-empty.

## 4. Commit Rule, Corrections & Late Constraints
- **Early commit:** Eligible only when `committed_id is None`, a category is known, `unknown_constraints` is empty, `confidence >= CONFIDENCE_THRESHOLD` (`0.75`), and filters have been unchanged for `WAIT_WORDS` (`2`) words. Only then is `tools.search(..., k=2)` called; if `len(hits) == 1`, the agent commits.
- **Corrections:** Scanning left-to-right overwrites earlier values so the latest mention wins. Correction cues (`wait`, `sorry`, `oops`, `actually`, `i mean`, `make that`, `nahi`, `matlab`, etc.) set `pending_correction = True`, locking commits until a complete replacement filter arrives. Standalone numbers update `size` during an active correction.
- **Late constraints:** `WAIT_WORDS = 2` prevents premature commits on trailing constraints, and `finish()` always re-evaluates the complete request.

## 5. Final Verification, Search Limit & Latency
- **Search budget & caching:** Every lookup goes through `_cached_search()` using `self.tools.search()`, keyed by sorted active filters so identical filter sets are never searched twice. `MAX_SEARCHES_PER_REQUEST = 6` caps all searches (reserving `1` for `finish()` during `observe()`).
- **No-exact-match alternatives:** Keeps category locked, relaxes `brand`/`colour` first, then budget, then `size` last (nearest size first, distinct product models, labelled `different size, may not fit`).
- **Measured on `dev.jsonl` (300 requests, `WAIT_WORDS = 2`):** `1.17` searches/request (`0.17` wasted), `0.04 ms/word` mean latency (`p95 0.20 ms`).
