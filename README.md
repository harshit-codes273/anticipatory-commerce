# Anticipatory Commerce

**Techfest, IIT Bombay 2026–27 — AgentX Problem Statement 1** · **Live Demo:** https://anticipatory-commerce.onrender.com

An offline, deterministic Python shopping agent that reads a shopper's request one word at a time, predicts structured filters (`category`, `colour`, `size`, `brand`, `max_price`, `min_price`) across English and Hindi–English (`code_mixed`) queries, commits early only when a unique product is safely entailed, and verifies the final answer against the full request. On the 300-request `dev.jsonl` benchmark, it achieves **1.000 accuracy**, **0 wrong commits**, **1.17 searches/request**, and a **42.5** score (vs. `20.0` baseline) using only the Python standard library.

---

## Architecture

```text
  Word stream (w1, w2, ...)
           │
           ▼
  ┌──────────────────────────────────────────────────────────┐
  │ agent/parser.py :: parse_words()                         │
  │  • 4-class tokeniser: value / cue / filler / unknown     │
  │  • Longest-first phrases, Hinglish, ranges, difflib      │
  │  • Correction lock & incomplete-phrase hold              │
  └───────────────────────────┬──────────────────────────────┘
                              │ (filters, is_incomplete, candidates, meta)
                              ▼
  ┌──────────────────────────────────────────────────────────┐
  │ agent/agent.py :: Agent                                  │
  │  • Confidence score [0.0, 1.0]                           │
  │  • Commit gate: conf >= 0.75, stable >= WAIT_WORDS (2),  │
  │    no unknown words, exactly 1 match via tools.search()  │
  │  • Cached search (MAX_SEARCHES_PER_REQUEST = 6)          │
  │  • finish(): full re-parse + 4-state verification        │
  └───────────────┬──────────────────────────┬───────────────┘
                  │                          │
                  ▼                          ▼
        evaluate.py / search.py        ui/server.py + ui/shop.html
        (Scoring & local search)       (Live editorial web demo)
```

---

## Quick Start (Under 5 Minutes)

**Prerequisites:** Python 3.9+ (standard library only — no `pip install`, no API keys, no Node.js required).

Run all commands from the repository root:

```powershell
# 1. Run all unit tests (20 tests)
python agent/test_parser_and_agent.py -v

# 2. Run the interactive CLI demo
python agent/demo.py "I want black Pacevo running shoes size nine under four thousand for my brother please"

# 3. Start the local web UI (Python backend + editorial frontend)
python ui/server.py
```

Then open `http://127.0.0.1:8000` in your browser (or visit the live deployment at https://anticipatory-commerce.onrender.com).

---

## Reproduce `dev.jsonl` Results

Run this single command from the repository root:

```powershell
python evaluate.py --agent agent/agent.py --log outputs/submission/dev_results.jsonl
```

- **Per-request predictions:** saved to `outputs/submission/dev_results.jsonl`
- **Printed summary:** saved in `outputs/submission/summary.txt`

---

## Measured Results (`dev.jsonl`, 300 Requests)

| Metric | Our Agent (`WAIT_WORDS = 2`) | Reference Baseline |
|---|---:|---:|
| **Accuracy** | **1.000** | 0.527 |
| **Wrong commits** | **0** (in 0 requests) | 0 |
| **Earliness** | **0.67 words** (4.7%, best possible 16.3%) | 0.00 words (0.0%) |
| **Searches / request** | **1.17** (wasted 0.17) | 1.53 (wasted 0.53) |
| **Latency** | **0.04 ms/word** (p95 0.29 ms) | 0.00 ms/word |
| **SCORE** | **42.5** | 20.0 |

### Breakdown by Tag

| Tag | Requests | Accuracy | Wrong Commits | Earliness | Score |
|---|---:|---:|---:|---:|---:|
| `plain` | 177 | 1.000 | 0 | 5.5% | 43.0 |
| `correction` | 55 | 1.000 | 0 | 3.6% | 42.0 |
| `late_constraint` | 50 | 1.000 | 0 | 3.3% | 41.3 |
| `code_mixed` | 25 | 1.000 | 0 | 4.7% | 42.5 |

**Last-word filter accuracy (300 requests):** `category 1.00`, `colour 1.00`, `size 1.00`, `brand 1.00`, `max_price 1.00`.

---

## Folder Structure

```text
.
├── agent/
│   ├── agent.py                 # Agent class (start, observe, finish, commit gate, caching)
│   ├── parser.py                # Offline rule-based parser (English + Hinglish, typos, ranges)
│   ├── demo.py                  # Interactive word-by-word CLI demo
│   └── test_parser_and_agent.py # Unit tests (20 tests)
├── ui/
│   ├── server.py                # Standard-library HTTP server (binds 127.0.0.1 locally, 0.0.0.0:$PORT on Render)
│   ├── shop.html                # Editorial catalogue UI
│   ├── shop.js                  # Live word-by-word client (uses /api/start, /api/step, /api/finish)
│   └── style.css                # Print-inspired stylesheet
├── api/
│   └── index.py                 # Vercel Python serverless wrapper
├── outputs/
│   ├── submission/
│   │   ├── dev_results.jsonl    # Final per-request predictions on dev.jsonl
│   │   └── summary.txt          # Final evaluate.py summary
│   └── ...                      # Analysis CSVs and tuning logs
├── docs/
│   ├── ARCHITECTURE.md          # Detailed 1-page architecture notes
│   ├── SUBMISSION_README.md     # Submission commands, metrics, and limitations
│   ├── data_analysis.md         # dev.jsonl & catalogue.csv analysis
│   └── PROJECT_NOTES.md         # Phase-by-phase notes
├── catalogue.csv                # 1,074-product catalogue (starter file)
├── dev.jsonl                    # 300-request development set (starter file)
├── search.py                    # Local catalogue search (starter file)
├── evaluate.py                  # Official scoring harness & baseline (starter file)
├── render.yaml                  # Render deployment blueprint
└── vercel.json                  # Vercel deployment configuration
```
