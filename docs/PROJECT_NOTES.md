# Anticipatory Commerce — Project Notes

**Challenge:** Techfest IIT Bombay 2026–27, AgentX — Problem Statement 1: Anticipatory Commerce  
**Team Goal:** Build an offline, rule-based Python shopping agent that reads a shopper's request one word at a time, predicts filters (`category`, `colour`, `size`, `brand`, `max_price`), searches early, commits as early as safely possible with zero wrong commits, and verifies its final answer.

---

## Environment

- **Python executable:** `<local-python-dir>\python.exe` (Python 3.14.3, standard library only)
- **Note:** Plain `python` in PATH points to a blocked Windows Store alias, so always use the full path above.

---

## Files in This Repository

### Original Starter Files (Do Not Edit or Move)
- `catalogue.csv` — 1,074 products (`product_id`, `title`, `brand`, `category`, `colour`, `size`, `price`, `description`). Each size is a separate row.
- `search.py` — Local exact-filter + keyword-overlap search over `catalogue.csv`.
- `dev.jsonl` — 300 sample requests with word-by-word tokens, gold `filters`, `target` product ID, `earliest` word index, and `tags`.
- `evaluate.py` — Scoring harness and `BaselineAgent`.
- `README.md` — Official starter-kit documentation.

### Project Folders
- `agent/` — Our agent implementation and helper modules.
- `outputs/` — Evaluation logs and analysis CSV tables.
- `docs/` — Project notes and data analysis reports.

---

## 8-Phase Roadmap

1. **Setup** — Folder structure, environment verification, project notes.
2. **Baseline Run** — Run `evaluate.py` on `dev.jsonl` and record baseline metrics.
3. **Data Analysis** — Inspect `evaluate.py` scoring rules and analyse `dev.jsonl` (synonyms, numbers, corrections, late constraints, code-mixed Hindi-English, ambiguity, danger cases).
4. **Engine** — Build the offline rule-based parser, filter state tracker, search manager, and commit/verify logic in `agent/`.
5. **Tuning** — Measure on `dev.jsonl`, eliminate wrong commits, improve earliness and filter accuracy, and reduce wasted searches.
6. **Interface** — Build a clean, editorial, print-inspired UI to demonstrate word-by-word predictions and commits.
7. **Extras** — Stretch goals: stronger code-mixed support, optional voice input, tunable wasted-search budget.
8. **Deliverables** — Final evaluation `--log`, 500-word abstract, and 3-minute demo video.

---

## Baseline Results (`evaluate.py` on `dev.jsonl`)

- **Requests:** 300
- **Accuracy:** `0.527`
- **Wrong commits:** `0` in `0` requests
- **Earliness:** `0.00` words before the end (`0.0%` of the request; best possible `16.3%`)
- **Searches/request:** `1.53` (wasted `0.53`)
- **Latency:** `0.00 ms/word`, p95 `0.00 ms`
- **SCORE:** `20.0`

| Tag | n | Accuracy | Wrong | Earliness | Score |
|---|---:|---:|---:|---:|---:|
| `code_mixed` | 25 | 0.480 | 0 | 0.0% | 18.6 |
| `correction` | 55 | 0.473 | 0 | 0.0% | 17.8 |
| `late_constraint` | 50 | 0.440 | 0 | 0.0% | 16.7 |
| `plain` | 177 | 0.559 | 0 | 0.0% | 21.2 |
