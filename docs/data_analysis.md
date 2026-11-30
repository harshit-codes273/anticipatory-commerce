# Phase 1–2: Scoring Rules & Data Analysis

This document records our exact reading of `evaluate.py` and our analysis of `dev.jsonl` (300 requests) against `catalogue.csv` (1,074 rows).

---

## Part A: `evaluate.py` Scoring Rules & Baseline Behaviour

### a) Multiple Commits & Repeat Commits
- **Yes**, an agent can commit more than once per request.
- In `run()` (lines 128–130):
  ```python
  if out.get("commit") and out["commit"] != current:
      current = out["commit"]
      commits.append((t, current))
  ```
- **Different product (`X` then `Y`):** Each commit to a *different* product is appended to `commits`. Every commit in `commits` where `c != target` adds `1` to `wrong_commits`, and **each** wrong commit subtracts `1.0` from the request's score.
- **Repeat commit of the same product (`X` then `X`):** Because of `out["commit"] != current`, committing the same `product_id` back-to-back is ignored and **not** counted twice.

### b) What `final` Means
- `final = agent.finish() or current` (line 133).
- `final` is the return value of `finish()`. If `finish()` returns `None` (or an empty string), it falls back to `current` (the last committed `product_id`).
- **Accuracy** is scored **only** on `final == target` (line 140).

### c) Exact Formulas for Earliness, Wrong Commits, and Wasted Searches
From `score_one()` (lines 138–145):
```python
n, target = len(req["words"]), req["target"]
correct = final == target
wrong = sum(1 for _, c in commits if c != target)
first_right = next((t for t, c in commits if c == target), None)
early = n - first_right if correct and not wrong and first_right else 0
wasted = max(0, searches - 1)
score = (W_CORRECT + W_EARLY * early / n if correct else 0) - P_WRONG * wrong - P_WASTE * min(wasted, 10)
```
With `W_CORRECT = 0.4`, `W_EARLY = 0.6`, `P_WRONG = 1.0`, `P_WASTE = 0.02`:
- **Wrong commits:** Every commit in `commits` where `c != target` costs `-1.0`. Even a single wrong commit also forces `early = 0` (`not wrong` becomes False).
- **Earliness:** `(n - first_right) / n` (words still to come when the target was first committed, divided by total words). Worth `+0.6 × earliness` **only if** `correct` is True, `wrong == 0`, and the target was committed during `observe()`.
- **Wasted searches:** `max(0, searches - 1)`, capped at `10` per request, costing `-0.02` each (so at most `-0.20`). The first search per request is free.

### d) What `BaselineAgent` Does Step by Step
1. `__init__`: Reads `catalogue.csv` and builds exact lowercase word lists for `category`, `colour`, `brand`, and `size`.
2. `start`: Clears `self.words = []`.
3. `observe(word)`: Appends `word` to `self.words` and returns `None` (never searches or commits early).
4. `finish()`:
   - Joins all words into lowercase text.
   - Matches exact `category` (plus simple plural-without-`s`), `colour`, and `brand` using word boundaries; if multiple match, the **last** position wins (`max(spots)`).
   - Matches `size` only after `size`, `uk`, or `waist` (single token).
   - Matches `max_price` only as digits/commas after `under`, `below`, `less than`, `within`, `max`, `up to`, or `budget`.
   - Runs `tools.search(text, filters, k=1)`. If empty, progressively drops filters in order: `max_price` → `size` → `brand` → `colour` → `category` until a result is found. Returns the top `product_id` (or `None`).

### e) How Optional `filters` in `observe()` Are Used
- In `run()` (lines 131–132), if `out.get("filters") is not None`, it overwrites `reported`.
- `filters` does **not** affect the numerical `SCORE`. It is used only for the diagnostic `filter_accuracy` table at the end of `evaluate.py` (comparing the last reported `filters` against the gold `filters`).

---

## Part B: `dev.jsonl` Data Analysis (300 Requests)

CSV tables for all sections are saved in `outputs/`.

### 1. Category Words (see `outputs/category_synonyms.csv`)
| Catalogue Category | Non-Literal Words / Phrases in `dev.jsonl` |
|---|---|
| `backpacks` | `bag pack`, `rucksack` |
| `caps` | *(literal only: `cap` / `caps`)* |
| `dresses` | *(literal only: `dress` / `dresses`)* |
| `headphones` | `headset` |
| `hoodies` | `hooded sweatshirt` (`hoodie` singular also used) |
| `jackets` | *(literal only: `jacket` / `jackets`)* |
| `jeans` | `denims`, `pair of jeans` |
| `kurtas` | *(literal only: `kurta` / `kurtas`)* |
| `running shoes` | `runners`, `jogging shoes`, `running sneakers` |
| `sandals` | `slides`, `floaters` |
| `shirts` | `casual shirt` (`shirt` singular also used) |
| `sneakers` | `casual sneakers`, `casual shoes` |
| `t-shirts` | `t shirt`, `tshirt`, `tee` |
| `track pants` | `trackpants`, `joggers` |
| `wallets` | *(literal only: `wallet` / `wallets`)* |
| `watches` | `wrist watch`, `wristwatch` (`watch` singular also used) |

### 2. Colour Words (see `outputs/colour_phrases.csv`)
- **US spelling:** `gray` → `grey`
- **Multi-word modifiers:** `navy blue` → `navy`, `olive green` → `olive`
- **Adjective form:** `golden` → `gold`
- **Hindi/Hinglish:** `kaala` → `black`, `gulabi` → `pink`, `laal` → `red`, `bhura` → `brown`

### 3. Budget & Size Expressions (see `outputs/budget_patterns.csv`)
- **Budget cues (English):** `under X`, `below X`, `within X`, `max X`, `up to X`, `not more than X`, `less than X`, `budget X`
- **Budget cues (Hindi/Hinglish):** `X se kam`, `X ke andar`, `X tak`
- **Currency & shorthand:** `Rs.`, `rs`, `₹`, `rupees`, `1.5k` / `4k` / `0.7k` (`k` = ×1,000), commas (`1,500`, `4,500`)
- **English number words:** `forty five hundred` (4500), `two thousand five hundred` (2500), `seven hundred` (700)
- **Hindi number words:** `pandrah sau` (1500), `satrah sau` (1700), `dhai hazaar` (2500), `saadhe teen hazaar` (3500), `paanch hazaar` (5000)
- **Size formats:** `size 9`, `size nine`, `size 6 UK`, `UK 8`, `waist 32`, `32 waist`, `M size`, `size M`, `small`/`medium`/`large`, `extra small` (`XS`), `extra large` (`XL`), `double XL` / `2XL` (`XXL`), `das number` (`10`)

### 4. Corrections (55 Requests — see `outputs/corrections.csv`)
- **Cue words observed:** `i mean` (15), `i meant` (11), `sorry` (9), `no, change that to` (9), `make that` (7), `wait` (6), `actually` (6), `no no` (5), `make it` (4), `oops` (3), `or rather` (3), `nahi` (2), `matlab` (2).
- **Which filters get corrected most often:**
  - `brand`: **23**
  - `size`: **19**
  - `colour`: **12**
  - `category`: **1** (`dev-0214`: `shirt` → `dress`)
- **10 Before → After Examples:**
  1. `dev-0003`: `size M, oops, XS` (`size`: M → XS)
  2. `dev-0017`: `black oops, grey` (`colour`: black → grey)
  3. `dev-0031`: `size 8 UK, sorry, size 7 UK` (`size`: 8 → 7)
  4. `dev-0040`: `medium ... no, change that to large` (`size`: M → L)
  5. `dev-0079`: `from Zentrail, sorry, from Urbanyx` (`brand`: Zentrail → Urbanyx)
  6. `dev-0094`: `by Pacevo ... actually, make it Kudova` (`brand`: Pacevo → Kudova)
  7. `dev-0130`: `in navy, nahi, in olive green` (`colour`: navy → olive)
  8. `dev-0199`: `Horavo, matlab Tikkra` (`brand`: Horavo → Tikkra)
  9. `dev-0214`: `Loomsy shirt ... no, change that to dress` (`category`: shirts → dresses)
  10. `dev-0274`: `size 10 ... sorry, I meant size nine` (`size`: 10 → 9)

### 5. Late Constraints (50 Requests — see `outputs/late_constraints.csv`)
- **Which filter arrives last:**
  - `size`: **21**
  - `colour`: **14**
  - `max_price`: **8**
  - `brand`: **7**
- **10 Examples (with `earliest` / `total_words`):**
  1. `dev-0006` (9/12): `...also, in blue for my brother` (`colour`)
  2. `dev-0010` (13/13): `...oh, and in blue` (`colour`)
  3. `dev-0014` (14/15): `...and from Strydo please` (`brand`)
  4. `dev-0021` (14/16): `...one more thing, large for office` (`size`)
  5. `dev-0022` (19/19): `...oh and it has to be size XL` (`size`)
  6. `dev-0045` (15/15): `...oh, and less than 4k` (`max_price`)
  7. `dev-0056` (15/15): `...and make sure it's Packwise brand` (`brand`)
  8. `dev-0095` (12/12): `...and um less than two thousand` (`max_price`)
  9. `dev-0123` (15/19): `...one more thing, size 8 UK need it this week` (`size`)
  10. `dev-0278` (12/14): `...ek aur baat, in navy blue chahiye please` (`colour`)

### 6. Code-Mixed Hindi–English (25 Requests — see `outputs/code_mixed_vocab.csv`)
All Hindi/Hinglish words found across the 25 requests:
- **Framing / Politeness:** `mujhe` (I want / for me), `mere liye` (for me), `bhaiya` (brother/shopkeeper), `dikhao` / `dikhao na` (show / please show), `chahiye` (want/need), `milega` / `hai kya` (is it available?), `kya aapke paas` (do you have), `ek` (one/a), `ka` / `wala` (of/from)
- **Connectors / Corrections:** `aur` / `aur haan` (and / oh and), `ek aur baat` (one more thing), `nahi` (no — correction), `matlab` (I mean — correction)
- **Colours:** `kaala` (black), `gulabi` (pink), `laal` (red), `bhura` (brown)
- **Budgets & Numbers:** `se kam` (less than / under), `ke andar` (within / under), `tak` (up to), `sau` (hundred), `hazaar` (thousand), `das` (10, e.g. `das number` = size 10), `paanch` (5), `teen` (3), `pandrah` (15), `satrah` (17), `dhai` (2.5 → 2500 with `hazaar`), `saadhe teen` (3.5 → 3500 with `hazaar`)

### 7. Earliness Distribution (see `outputs/earliness_summary.csv`)
- **Requests where `earliest == total_words` (last word):** `102 / 300` (**34.0%**)
- **Distribution of `earliest / total_words`:**
  - `< 60%`: `27` requests
  - `60% – 79%`: `78` requests
  - `80% – 99%`: `93` requests
  - `100% (last word)`: `102` requests
- **Mean `earliest / total_words`:** `0.837` (median `0.846`, min `0.333`, max `1.000`)
- **Average fraction of words remaining at `earliest`:** **16.3%**

### 8. Ambiguity
- When **all** gold filters are applied, **300 / 300** requests match **exactly 1** row in `catalogue.csv`.
- When **`size` is ignored**, **262 / 300** (87.3%) requests match **more than 1** catalogue row (because each size is a separate row). Committing without a confirmed size for sized categories is therefore almost always unsafe.

### 9. Danger Cases
- **105 / 300** requests (35.0%) contain either a `correction` (55) or a `late_constraint` (50), with 0 overlap.
- Among those, **34** `correction` requests and **29** `late_constraint` requests (**63 total**) have `earliest < total_words` — meaning a filter or trailing filler words arrive after the `earliest` point, or an earlier value gets overwritten mid-sentence. Committing blindly at the first single-row match without checking for missing expected fields (especially `size`) or trailing correction cues risks a `-1.0` wrong-commit penalty.
