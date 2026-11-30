"""Vercel Python serverless entrypoint wrapping ui/server.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "ui") not in sys.path:
    sys.path.insert(0, str(ROOT / "ui"))
if str(ROOT / "agent") not in sys.path:
    sys.path.insert(0, str(ROOT / "agent"))

from server import RequestHandler  # noqa: E402


class handler(RequestHandler):
    """Vercel expects a subclass of BaseHTTPRequestHandler named `handler`."""
    pass
