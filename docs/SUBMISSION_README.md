# Anticipatory Commerce — Submission Guide

Offline, rule-based anticipatory shopping agent for Techfest IIT Bombay AgentX (Problem Statement 1).

## Run Commands

```powershell
# 1. Run unit tests (14 tests)
python agent/test_parser_and_agent.py -v

# 2. Evaluate on dev.jsonl (writes submission log)
python evaluate.py --agent agent/agent.py --log outputs/submission/dev_results.jsonl

# 3. Interactive CLI demo
python agent/demo.py "I want black Pacevo running shoes size nine under four thousand for my brother please"

# 4. Local web UI (customer page at /, technical trace at /details, bound to 127.0.0.1:8000)
python ui/server.py
```

*(Note: On Windows, if `python` points to a Windows Store alias, use your installed Python 3.9+ executable path directly.)*

## Results on `dev.jsonl` (`WAIT_WORDS = 2`)

From [outputs/submission/summary.txt](../outputs/submission/summary.txt):

| Metric | Our Agent | Baseline |
|---|---:|---:|
| **Accuracy** | **1.000** | 0.527 |
| **Wrong commits** | **0** (in 0 requests) | 0 |
| **Earliness** | **0.67 words** (4.7%, best possible 16.3%) | 0.00 words (0.0%) |
| **Searches / request** | **1.17** (wasted 0.17) | 1.53 (wasted 0.53) |
| **Latency** | **0.04 ms/word** (p95 0.20 ms) | 0.00 ms/word |
| **SCORE** | **42.5** | 20.0 |

### Breakdown by Tag

| Tag | Requests | Accuracy | Wrong Commits | Earliness | Score |
|---|---:|---:|---:|---:|---:|
| `plain` | 177 | 1.000 | 0 | 5.5% | 43.0 |
| `correction` | 55 | 1.000 | 0 | 3.6% | 42.0 |
| `late_constraint` | 50 | 1.000 | 0 | 3.3% | 41.3 |
| `code_mixed` | 25 | 1.000 | 0 | 4.7% | 42.5 |

**Last-word filter accuracy (300 requests):** `category 1.00`, `colour 1.00`, `size 1.00`, `brand 1.00`, `max_price 1.00`.

### Noise Robustness (`WAIT_WORDS = 2`)

Tested by inserting unseen conversational words at different positions in `dev.jsonl`:
- `outputs/dev_noisy.jsonl`: accuracy `0.997`, wrong commits `0`, score `41.4`
- `outputs/dev_noisy2.jsonl`: accuracy `0.990`, wrong commits `0`, score `39.5`

## Limitations
- **Safety-first earliness trade-off:** `WAIT_WORDS = 2` eliminates wrong commits (`0` across `dev`, `dev_noisy`, `dev_noisy2`), which leaves earliness at `4.7%` vs the `16.3%` oracle ceiling.
- **Closed vocabulary & Hinglish coverage:** Uses explicit dictionaries and `difflib` typo matching (`cutoff=0.80`); unseen domain synonyms, new brands/colours, or Hindi number words outside the covered set are flagged as `not understood` in the UI rather than guessed.
- **Ambiguous multi-category queries:** Broad terms like `shoes` or `pants` search each candidate category via `tools.search`, using 2–3 searches instead of 1.
