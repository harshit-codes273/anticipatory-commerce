"""Local HTTP server for the Anticipatory Commerce Shop interface.

Listens only on 127.0.0.1 and uses the exact same Agent, parser, and search
engine over catalogue.csv as evaluate.py.

Routes:
    /         Customer shopping page (single complete interface)

Usage:
    python ui/server.py
"""
import json
import os
import sys
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agent"))

from agent import Agent
from evaluate import Tools
from parser import clean_token, parse_words
from search import load_catalogue, search

HOST = "127.0.0.1"
PORT = 8000

CATALOGUE = load_catalogue()
TOTAL_CATALOGUE_COUNT = len(CATALOGUE)
CATALOGUE_BY_ID = {p["product_id"]: p for p in CATALOGUE}
SESSIONS = {}

STATIC_FILES = {
    "/": ("shop.html", "text/html; charset=utf-8"),
    "/index.html": ("shop.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/shop.js": ("shop.js", "application/javascript; charset=utf-8"),
}


def _search_catalogue(query, active_filters, candidates, k=TOTAL_CATALOGUE_COUNT):
    """Run real catalogue search across exact category or candidate categories."""
    if not candidates or active_filters.get("category") is not None:
        return search(query, active_filters, k=k)
    merged = {}
    for cat in candidates:
        sub = dict(active_filters, category=cat)
        for p in search(query, sub, k=k):
            merged[p["product_id"]] = p
    hits = list(merged.values())
    hits.sort(key=lambda p: (-p.get("score", 0), p["price"]))
    return hits[:k]


def _format_constraint_label(key, active, candidates):
    """Format a human-readable label and value for a funnel stage."""
    if key == "category_group":
        return "Category", " or ".join(candidates)
    if key == "category":
        return "Category", active["category"]
    if key == "colour":
        return "Colour", active["colour"]
    if key == "size":
        return "Size", str(active["size"])
    if key == "brand":
        return "Brand", active["brand"]
    if key == "price":
        lo = active.get("min_price")
        hi = active.get("max_price")
        if lo is not None and hi is not None:
            return "Budget", f"Rs. {lo}–{hi}"
        if hi is not None:
            return "Budget", f"Under Rs. {hi}"
        if lo is not None:
            return "Budget", f"Over Rs. {lo}"
    return key, str(active.get(key, ""))


def _build_funnel(sess, active, candidates):
    """Build real step-by-step catalogue narrowing funnel in constraint arrival order."""
    present_keys = []
    if active.get("category") is not None:
        present_keys.append("category")
    elif candidates:
        present_keys.append("category_group")
    for k in ("colour", "size", "brand"):
        if active.get(k) is not None:
            present_keys.append(k)
    if active.get("max_price") is not None or active.get("min_price") is not None:
        present_keys.append("price")

    order = [k for k in sess.get("filter_order", []) if k in present_keys]
    for k in present_keys:
        if k not in order:
            order.append(k)
    sess["filter_order"] = order

    funnel = [{"key": "all", "label": "Catalogue", "value": "All products", "count": TOTAL_CATALOGUE_COUNT}]
    cumulative = {}
    use_candidates = ()

    for k in order:
        if k == "category_group":
            use_candidates = candidates
        elif k == "category":
            use_candidates = ()
            cumulative["category"] = active["category"]
        elif k == "price":
            if active.get("max_price") is not None:
                cumulative["max_price"] = active["max_price"]
            if active.get("min_price") is not None:
                cumulative["min_price"] = active["min_price"]
        else:
            cumulative[k] = active[k]

        hits = _search_catalogue("", cumulative, use_candidates, k=TOTAL_CATALOGUE_COUNT)
        label, val = _format_constraint_label(k, active, candidates)
        funnel.append({"key": k, "label": label, "value": val, "count": len(hits)})

    return funnel


def _build_commit_reasons(product, active, candidates):
    """Explain why the single committed product satisfies every entered constraint."""
    reasons = []
    if active.get("category"):
        reasons.append(f"Category matches '{product['category']}'")
    elif candidates:
        reasons.append(f"Category '{product['category']}' fits your footwear/item request")
    if active.get("colour"):
        reasons.append(f"Colour is {product['colour']}")
    if active.get("brand"):
        reasons.append(f"Brand is {product['brand']}")
    if active.get("size"):
        reasons.append(f"Available in size {product['size']}")
    if active.get("min_price") is not None and active.get("max_price") is not None:
        reasons.append(f"Price Rs. {product['price']} is within Rs. {active['min_price']}–{active['max_price']}")
    elif active.get("max_price") is not None:
        reasons.append(f"Price Rs. {product['price']} is under Rs. {active['max_price']}")
    elif active.get("min_price") is not None:
        reasons.append(f"Price Rs. {product['price']} is over Rs. {active['min_price']}")
    return reasons


def _evaluate_live_gate(sess, step_num, parsed, is_incomplete, candidates, unknown_constraints):
    """Compute real funnel, matching products, and Entailment Gate state."""
    agent = sess["agent"]
    active = {k: v for k, v in parsed.items() if v is not None}
    has_cat = (active.get("category") is not None) or bool(candidates)
    query = " ".join(clean_token(w) for w in sess["words"] if clean_token(w))

    funnel = _build_funnel(sess, active, candidates)

    if unknown_constraints:
        sess["committed"] = None
        sess["commit_step"] = None
        return {
            "total_count": TOTAL_CATALOGUE_COUNT,
            "funnel": funnel,
            "matching_count": 0,
            "matches": [],
            "gate_status": "NOT_UNDERSTOOD",
            "committed_product": None,
            "commit_id": None,
            "commit_reasons": [],
            "no_match_reason": f"Unknown constraint(s): {', '.join(unknown_constraints)}",
            "alternatives": [],
        }

    size_msg = agent._size_range_message(active, candidates)
    all_hits = [] if size_msg else _search_catalogue(query, active, candidates, k=TOTAL_CATALOGUE_COUNT)
    matching_count = len(all_hits)

    # Entailment Gate: commit ONLY when exactly 1 product remains, query isn't mid-phrase, and category is known
    if matching_count == 1 and not is_incomplete and has_cat:
        prod = all_hits[0]
        if sess["committed"] != prod["product_id"]:
            sess["committed"] = prod["product_id"]
            sess["commit_step"] = step_num
        return {
            "total_count": TOTAL_CATALOGUE_COUNT,
            "funnel": funnel,
            "matching_count": 1,
            "matches": [prod],
            "gate_status": "COMMIT",
            "committed_product": prod,
            "commit_id": prod["product_id"],
            "commit_reasons": _build_commit_reasons(prod, active, candidates),
            "no_match_reason": "",
            "alternatives": [],
        }

    # Any other count cancels any prior commit immediately
    sess["committed"] = None
    sess["commit_step"] = None

    if matching_count == 0:
        reason, alts = agent._build_no_match_alternatives(query, active, candidates)
        return {
            "total_count": TOTAL_CATALOGUE_COUNT,
            "funnel": funnel,
            "matching_count": 0,
            "matches": [],
            "gate_status": "NO_MATCH",
            "committed_product": None,
            "commit_id": None,
            "commit_reasons": [],
            "no_match_reason": reason,
            "alternatives": [{"product": a["product"], "diffs": a["diffs"]} for a in alts],
        }

    # Multiple matches (or still incomplete / waiting for category)
    return {
        "total_count": TOTAL_CATALOGUE_COUNT,
        "funnel": funnel,
        "matching_count": matching_count,
        "matches": all_hits[:6] if (active or candidates) else [],
        "gate_status": "WAITING",
        "committed_product": None,
        "commit_id": None,
        "commit_reasons": [],
        "no_match_reason": "",
        "alternatives": [],
    }


def _step_one(sess, word, is_last):
    """Feed one word to the session's Agent and compute live Entailment Gate state."""
    agent = sess["agent"]
    tools = sess["tools"]
    out = agent.observe(word) or {}
    sess["words"].append(word)
    step_num = len(sess["words"])

    parsed, is_incomplete, candidates, typo_fixes, unknown_constraints = parse_words(
        sess["words"],
        enable_correction_lock=False,
        enable_numword_size_fix=True,
        return_meta=True,
    )
    active_filters = {k: v for k, v in parsed.items() if v is not None}

    prev = sess["prev_filters"]
    corrected_fields = [k for k, v in active_filters.items() if k in prev and prev[k] != v]
    changes = []
    for k, v in active_filters.items():
        if k not in prev:
            changes.append(f"{k}: {v}")
        elif prev[k] != v:
            changes.append(f"{k}: {prev[k]} -> {v}")
    sess["prev_filters"] = dict(active_filters)

    live = _evaluate_live_gate(
        sess, step_num, parsed, is_incomplete, candidates, unknown_constraints
    )

    action = f"COMMIT {live['commit_id']}" if live["commit_id"] else ("FINAL" if is_last else "WAIT")

    payload = {
        "step": step_num,
        "word": word,
        "words_so_far": list(sess["words"]),
        "filters": active_filters,
        "candidates": list(candidates),
        "corrected_fields": corrected_fields,
        "changes": changes,
        "confidence": out.get("confidence", 0.0),
        "action": action,
        "searches": tools.searches,
        "typo_fixes": typo_fixes,
        "unknown_words": unknown_constraints,
        "is_done": is_last,
        "final": None,
        **live,
    }

    if is_last:
        final_id = agent.finish() or sess["committed"]
        selected = None
        if agent.status in ("exact match", "several matches") and final_id in CATALOGUE_BY_ID:
            selected = CATALOGUE_BY_ID[final_id]
        decided_when = (
            f"committed at word {sess['commit_step']}"
            if sess["commit_step"] is not None
            else "decided after the full request"
        )
        payload["searches"] = tools.searches
        payload["final"] = {
            "status": agent.status,
            "decided_when": decided_when,
            "reason": agent.no_match_reason,
            "follow_up": agent.follow_up_question,
            "unknown_words": agent.unknown_constraints,
            "typo_fixes": agent.typo_fixes,
            "selected_product": selected,
            "alternatives": [
                {"product": a["product"], "diffs": a["diffs"]} for a in agent.alternatives
            ],
        }

    return payload


class RequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/catalogue":
            self._send_json({"total": TOTAL_CATALOGUE_COUNT, "products": CATALOGUE})
            return
        if path in STATIC_FILES:
            fname, ctype = STATIC_FILES[path]
            content = (UI_DIR / fname).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self):
        if self.path == "/api/start":
            data = self._read_json()
            text = (data.get("text") or "").strip()
            planned_words = text.split()
            sid = str(uuid.uuid4())
            tools = Tools()
            agent = Agent(tools)
            agent.start(f"ui-{sid[:8]}")
            SESSIONS[sid] = {
                "agent": agent,
                "tools": tools,
                "planned_words": planned_words,
                "words": [],
                "committed": None,
                "commit_step": None,
                "prev_filters": {},
                "filter_order": [],
            }
            self._send_json({
                "session_id": sid,
                "words": planned_words,
                "total_words": len(planned_words),
                "total_count": TOTAL_CATALOGUE_COUNT,
            })
            return

        if self.path == "/api/step":
            data = self._read_json()
            sid = data.get("session_id")
            sess = SESSIONS.get(sid)
            if not sess:
                # Reconstruct session if running in a stateless serverless instance
                history = data.get("history")
                if isinstance(history, list):
                    tools = Tools()
                    agent = Agent(tools)
                    agent.start(f"ui-{str(sid or 'anon')[:8]}")
                    sess = {
                        "agent": agent,
                        "tools": tools,
                        "planned_words": list(history),
                        "words": [],
                        "committed": None,
                        "commit_step": None,
                        "prev_filters": {},
                    }
                    for hw in history:
                        _step_one(sess, str(hw), False)
                    if sid:
                        SESSIONS[sid] = sess
                else:
                    self._send_json({"error": "Invalid or expired session"}, status=404)
                    return

            if "word" in data and data["word"] is not None:
                word = str(data["word"]).strip()
                is_last = bool(data.get("is_last", False))
            else:
                idx = len(sess["words"])
                planned = sess["planned_words"]
                if idx >= len(planned):
                    self._send_json({"error": "Request already finished"}, status=400)
                    return
                word = planned[idx]
                is_last = (idx + 1) == len(planned)

            payload = _step_one(sess, word, is_last)
            payload["total_words"] = max(len(sess["planned_words"]), len(sess["words"]))
            self._send_json(payload)
            return

        if self.path == "/api/finish":
            data = self._read_json()
            sid = data.get("session_id")
            text = (data.get("text") or "").strip()
            target_words = text.split()
            if not target_words:
                self._send_json({"error": "Empty request"}, status=400)
                return

            sess = SESSIONS.get(sid) if sid else None
            if not sess or sess["words"] != target_words[: len(sess["words"])]:
                sid = str(uuid.uuid4())
                tools = Tools()
                agent = Agent(tools)
                agent.start(f"ui-{sid[:8]}")
                sess = {
                    "agent": agent,
                    "tools": tools,
                    "planned_words": target_words,
                    "words": [],
                    "committed": None,
                    "commit_step": None,
                    "prev_filters": {},
                    "filter_order": [],
                }
                SESSIONS[sid] = sess

            last_payload = None
            start_idx = len(sess["words"])
            if start_idx >= len(target_words):
                agent = sess["agent"]
                tools = sess["tools"]
                parsed, is_incomplete, candidates, typo_fixes, unknown_constraints = parse_words(
                    sess["words"],
                    enable_correction_lock=False,
                    enable_numword_size_fix=True,
                    return_meta=True,
                )
                active_filters = {k: v for k, v in parsed.items() if v is not None}
                live = _evaluate_live_gate(
                    sess, len(sess["words"]), parsed, is_incomplete, candidates, unknown_constraints
                )
                final_id = agent.finish() or sess["committed"]
                selected = None
                if agent.status in ("exact match", "several matches") and final_id in CATALOGUE_BY_ID:
                    selected = CATALOGUE_BY_ID[final_id]
                decided_when = (
                    f"committed at word {sess['commit_step']}"
                    if sess["commit_step"] is not None
                    else "decided after the full request"
                )
                last_payload = {
                    "session_id": sid,
                    "step": len(sess["words"]),
                    "words_so_far": list(sess["words"]),
                    "filters": active_filters,
                    "candidates": list(candidates),
                    "searches": tools.searches,
                    "typo_fixes": typo_fixes,
                    "unknown_words": unknown_constraints,
                    "is_done": True,
                    **live,
                    "final": {
                        "status": agent.status,
                        "decided_when": decided_when,
                        "reason": agent.no_match_reason,
                        "follow_up": agent.follow_up_question,
                        "unknown_words": agent.unknown_constraints,
                        "typo_fixes": agent.typo_fixes,
                        "selected_product": selected,
                        "alternatives": [
                            {"product": a["product"], "diffs": a["diffs"]}
                            for a in agent.alternatives
                        ],
                    },
                }
            else:
                for i in range(start_idx, len(target_words)):
                    is_last = (i + 1) == len(target_words)
                    last_payload = _step_one(sess, target_words[i], is_last)
                last_payload["session_id"] = sid

            self._send_json(last_payload)
            return

        if self.path == "/api/reset":
            data = self._read_json()
            sid = data.get("session_id")
            SESSIONS.pop(sid, None)
            self._send_json({"ok": True})
            return

        self._send_json({"error": "Not found"}, status=404)


def main():
    env_port = os.environ.get("PORT")
    host = "0.0.0.0" if env_port else HOST
    port = int(env_port) if env_port else PORT
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    server = ThreadingHTTPServer((host, port), RequestHandler)
    print(f"Serving Anticipatory Commerce UI at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
