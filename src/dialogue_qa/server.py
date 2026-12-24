"""Local web interface built on the standard library's http.server."""
from __future__ import annotations

import json
import math
import sys
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .checks import CheckConfig, run_checks
from .config import KNOWN_CODES
from .llm import DEFAULT_MODEL, review_entries
from .loaders import LoadError, load_dialogue, load_glossary
from .report import RENDERERS, summarize

MAX_UPLOAD = 5 * 1024 * 1024  # dialogue and glossary together
# JSON escaping can make the request several times larger than the files.
MAX_BODY = 6 * MAX_UPLOAD + 64 * 1024
STATIC = Path(__file__).parent / "static"
LOOPBACK = ("127.0.0.1", "localhost")
CSP = ("default-src 'none'; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class RequestError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def options() -> dict[str, Any]:
    defaults = CheckConfig()
    return {"codes": sorted(KNOWN_CODES), "model": DEFAULT_MODEL,
            "min_ratio": defaults.min_ratio, "max_ratio": defaults.max_ratio}


def sample() -> dict[str, str]:
    return {
        "filename": "sample_dialogue.json",
        "dialogue": (STATIC / "sample_dialogue.json").read_text(encoding="utf-8"),
        "glossary": (STATIC / "sample_glossary.json").read_text(encoding="utf-8"),
    }


def _text(payload: dict, key: str) -> str:
    value = payload.get(key, "")
    if not isinstance(value, str):
        raise RequestError(f"'{key}' must be text")
    return value


def _ratio(payload: dict, key: str, default: float) -> float:
    value = payload.get(key, default)
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise RequestError(f"'{key}' must be a number")
    return float(value)


def _load(dialogue: str, glossary: str, suffix: str):
    """Parse uploads through the normal loaders, using fixed temporary names."""
    with tempfile.TemporaryDirectory() as folder:
        dialogue_path = Path(folder) / f"dialogue{suffix}"
        glossary_path = Path(folder) / "glossary.json"
        try:
            dialogue_path.write_text(dialogue, encoding="utf-8", newline="")
            entries = load_dialogue(dialogue_path)
            terms = {}
            if glossary.strip():
                glossary_path.write_text(glossary, encoding="utf-8")
                terms = load_glossary(glossary_path)
        except LoadError as exc:
            message = str(exc).replace(str(dialogue_path), "the dialogue file")
            raise RequestError(
                message.replace(str(glossary_path), "the glossary")) from exc
    return entries, terms


def check(payload: Any) -> dict[str, Any]:
    """Run the checks for one request from the page."""
    if not isinstance(payload, dict):
        raise RequestError("request must be a JSON object")
    dialogue, glossary = _text(payload, "dialogue"), _text(payload, "glossary")
    if not dialogue.strip():
        raise RequestError("choose a file or paste dialogue JSON first")
    size = sum(len(t.encode("utf-8", "replace")) for t in (dialogue, glossary))
    if size > MAX_UPLOAD:
        raise RequestError("files are larger than 5 MB", 413)

    # The name only selects the parser and labels reports; it is never a path.
    name = _text(payload, "filename").replace("\\", "/").split("/")[-1]
    name = "".join(c for c in name if c.isprintable() and c != "`")[:100]
    name = name or "pasted.json"
    suffix = ".csv" if name.lower().endswith(".csv") else ".json"

    defaults = CheckConfig()
    low = _ratio(payload, "min_ratio", defaults.min_ratio)
    high = _ratio(payload, "max_ratio", defaults.max_ratio)
    if not 0 <= low <= high:
        raise RequestError("need 0 <= minimum ratio <= maximum ratio")
    disabled = payload.get("disabled_checks", [])
    if not isinstance(disabled, list) or not all(
            isinstance(c, str) and c in KNOWN_CODES for c in disabled):
        raise RequestError("unknown check code in 'disabled_checks'")

    entries, terms = _load(dialogue, glossary, suffix)
    issues = run_checks(entries, terms, CheckConfig(low, high))
    notes: list[str] = []
    if payload.get("llm") is True:
        model = _text(payload, "model").strip() or DEFAULT_MODEL
        extra, notes = review_entries(entries, model=model)
        issues += extra
    issues = [i for i in issues if i.code not in disabled]
    return {
        "entries": len(entries),
        "summary": summarize(issues),
        "notes": notes,
        "issues": [i.to_dict() for i in issues],
        "reports": {fmt: render(issues, name, len(entries), notes)
                    for fmt, render in RENDERERS.items()},
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "DialogueQA"
    timeout = 30

    def log_message(self, format: str, *args: Any) -> None:
        pass  # keep the terminal quiet

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: Any) -> None:
        self._send(status, json.dumps(data).encode("ascii"),
                   "application/json")

    def _allowed_host(self) -> bool:
        """Block DNS rebinding when the server only listens on loopback."""
        address, port = self.server.server_address[:2]
        if address != "127.0.0.1":
            return True
        return self.headers.get("Host") in {f"{h}:{port}" for h in LOOPBACK}

    def do_GET(self) -> None:
        if not self._allowed_host():
            self._json(403, {"error": "unexpected Host header"})
        elif self.path == "/":
            self._send(200, (STATIC / "index.html").read_bytes(),
                       "text/html; charset=utf-8")
        elif self.path == "/api/options":
            self._json(200, options())
        elif self.path == "/api/sample":
            self._json(200, sample())
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        try:
            if not self._allowed_host():
                raise RequestError("unexpected Host header", 403)
            if self.path != "/api/check":
                raise RequestError("not found", 404)
            # Requiring JSON stops other websites posting here with a plain form.
            if self.headers.get_content_type() != "application/json":
                raise RequestError("Content-Type must be application/json", 415)
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                raise RequestError("Content-Length is required", 411) from None
            if not 0 <= length <= MAX_BODY:
                raise RequestError("files are larger than 5 MB", 413)
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, RecursionError):
                raise RequestError("request is not valid JSON") from None
            self._json(200, check(payload))
        except RequestError as exc:
            self._json(exc.status, {"error": str(exc)})
        except (ValueError, RecursionError):
            self._json(400, {"error": "the file could not be processed"})
        except Exception as exc:  # never drop the connection without a reply
            print(f"Error: {exc!r}", file=sys.stderr)
            self._json(500, {"error": "internal error, see the terminal"})


def create_server(host: str = "127.0.0.1",
                  port: int = 8765) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def serve(host: str, port: int, open_browser: bool = True) -> int:
    try:
        server = create_server(host, port)
    except (OSError, OverflowError) as exc:
        print(f"Error: cannot start on {host}:{port}: {exc}", file=sys.stderr)
        return 2
    shown = "127.0.0.1" if host == "0.0.0.0" else host
    url = f"http://{shown}:{server.server_address[1]}/"
    if host not in LOOPBACK:
        print("Warning: there is no authentication; anyone who can reach "
              "this address can use the server.")
    print(f"Dialogue QA Evaluator is running at {url} (Ctrl+C to stop)",
          flush=True)
    with server:
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")
    return 0
