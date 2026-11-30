# Anticipatory Commerce — Integrated Application

**Techfest, IIT Bombay 2026–27 — Problem Statement 1**

This integrated deliverable combines:
- **Original Python Backend** (`agent/`, `search.py`, `catalogue.csv`, `evaluate.py`, `ui/server.py`) — preserved with full benchmark performance (**SCORE 42.5**, **Accuracy 1.000**, **0 wrong commits** across 300 requests).
- **Lovable React/TanStack Frontend** (`frontend/`) — artistic midnight UI with animated light trails, floating parallax orbs, live intent chips, real 1,074-product catalogue narrowing funnel, and Entailment Gate.

---

## Prerequisites

- **Python 3.9+** (standard library only — no `pip install` needed)
- **Node.js 20+** and **npm**

---

## 1. Start the Python Backend (Port 8000)

From `anticipatory-commerce-integrated`:

```powershell
python ui/server.py
```

*(Or if using a specific Python binary, e.g. `C:\Users\shrut\.local\bin\python3.15.exe ui/server.py`.)*

The Python backend serves:
- `GET /api/catalogue` — all 1,074 real products from `catalogue.csv`
- `POST /api/start` — initialize an agent session
- `POST /api/step` — feed one completed word to `Agent.observe(word)`
- `POST /api/finish` — finalize with `Agent.finish()`
- `POST /api/reset` — clean up a session

---

## 2. Install & Start the React Frontend (Port 3000)

In a second terminal, from `anticipatory-commerce-integrated/frontend`:

```powershell
npm install
npm run dev
```

Vite proxies all `/api/*` requests directly to `http://127.0.0.1:8000`.
Open the URL printed by Vite (typically `http://localhost:3000`).

---

## 3. Build & Verification Commands

### Backend Unit Tests & Benchmark
From `anticipatory-commerce-integrated`:
```powershell
python agent/test_parser_and_agent.py
python evaluate.py --agent agent/agent.py
```

### Frontend Tests & Production Build
From `anticipatory-commerce-integrated/frontend`:
```powershell
npm test
npm run build
```
