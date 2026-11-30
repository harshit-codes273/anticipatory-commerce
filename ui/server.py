"""Local HTTP server for the Anticipatory Commerce interface.

Listens only on 127.0.0.1 and uses the exact same Agent and evaluate.Tools
as evaluate.py. No separate parsing or search logic lives here.

Routes:
    /         Customer shopping page
    /details  Technical word-by-word trace page

Usage:
    python ui/server.py
"""
import json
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
from search import load_catalogue

HOST = "127.0.0.1"
PORT = 8000

CATALOGUE_BY_ID = {p["product_id"]: p for p in load_catalogue()}
SESSIONS = {}

STATIC_FILES = {
    "/": ("shop.html", "text/html; charset=utf-8"),
    "/index.html": ("shop.html", "text/html; charset=utf-8"),
    "/details": ("details.html", "text/html; charset=utf-8"),
    "/details.html": ("details.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/shop.js": ("shop.js", "application/javascript; charset=utf-8"),
    "/details.js": ("details.js", "application/javascript; charset=utf-8"),
}


def _step_one(sess, word, is_last):
    """Feed one word to the session's Agent; call finish() only when is_last is True."""
    agent = sess["agent"]
    tools = sess["tools"]
    out = agent.observe(word) or {}
    sess["words"].append(word)
    step_num = len(sess["words"])

    filters = out.get("filters") or {}
    active_filters = {k: v for k, v in filters.items() if v is not None}

    prev = sess["prev_filters"]
    corrected_fields = [k for k, v in active_filters.items() if k in prev and prev[k] != v]
    changes = []
    for k, v in active_filters.items():
        if k not in prev:
            changes.append(f"{k}: {v}")
        elif prev[k] != v:
            changes.append(f"{k}: {prev[k]} -> {v}")
    sess["prev_filters"] = dict(active_filters)

    commit_id = out.get("commit")
    if commit_id:
        sess["committed"] = commit_id
        if sess["commit_step"] is None:
            sess["commit_step"] = step_num

    if commit_id:
        action = f"COMMIT {commit_id}"
    elif is_last:
        action = "FINAL"
    else:
        action = "WAIT"

    payload = {
        "step": step_num,
        "word": word,
        "words_so_far": list(sess["words"]),
        "filters": active_filters,
        "corrected_fields": corrected_fields,
        "changes": changes,
        "confidence": out.get("confidence", 0.0),
        "action": action,
        "commit_id": commit_id,
        "committed_product": CATALOGUE_BY_ID.get(sess["committed"]) if sess["committed"] else None,
        "searches": tools.searches,
        "typo_fixes": agent.typo_fixes,
        "is_done": is_last,
        "final": None,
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
            }
            self._send_json({"session_id": sid, "words": planned_words, "total_words": len(planned_words)})
            return

        if self.path == "/api/step":
            data = self._read_json()
            sid = data.get("session_id")
            sess = SESSIONS.get(sid)
            if not sess:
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
            # If no session or earlier words changed, start a fresh session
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
                }
                SESSIONS[sid] = sess

            last_payload = None
            start_idx = len(sess["words"])
            if start_idx >= len(target_words):
                # All words already observed (e.g. trailing space before Find/Enter); run finish()
                agent = sess["agent"]
                tools = sess["tools"]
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
                    "filters": {k: v for k, v in (agent.observe_last_filters() if hasattr(agent, "observe_last_filters") else sess["prev_filters"]).items()},
                    "committed_product": CATALOGUE_BY_ID.get(sess["committed"]) if sess["committed"] else None,
                    "searches": tools.searches,
                    "is_done": True,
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
    port = PORT
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    server = ThreadingHTTPServer((HOST, port), RequestHandler)
    print(f"Serving Anticipatory Commerce UI at http://{HOST}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
