"""Local web board for tickets and sub-tasks (stdlib only, binds to 127.0.0.1)."""
from __future__ import annotations

import errno
import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import store
from store import TicketError

VIEWER = Path(__file__).with_name("viewer.html")
MAX_BODY = 64 * 1024
LOCAL_HOST = re.compile(r"^(127\.0\.0\.1|localhost)(:\d+)?$")


def create_from_body(body: dict) -> dict:
    """Create a ticket exactly as `./ag ticket new` does (id scan, remote claim, lock, templates)."""
    kind, title = body.get("type"), str(body.get("title") or "").strip()
    if not title or len(title) > 200:
        raise TicketError("title is required (200 characters max)")
    description = str(body.get("description") or "")
    if len(description) > 20000:
        raise TicketError("description is too long (20000 characters max)")
    labels = [str(x).strip() for x in body.get("labels") or [] if str(x).strip()]
    docs = ["idea"] if kind == "feature" and body.get("start") == "idea" else None
    ticket = store.create_ticket(kind, title, body.get("priority") or "P2", labels, docs, None, description)
    return {"id": ticket.id, "folder": store.rel(ticket.folder)}


def board_payload() -> dict:
    tickets = []
    for ticket in store.load_all():
        done, total = ticket.progress()
        tickets.append({**ticket.ordered(), "status": ticket.status(), "stored_status": ticket.data.get("status"),
                        "progress": [done, total], "folder": store.rel(ticket.folder)})
    return {"tickets": tickets, "ticket_statuses": store.TICKET_STATUSES, "manual_statuses": store.MANUAL_STATUSES,
            "task_statuses": store.TASK_STATUSES, "problems": store.validate(),
            "ticket_types": list(store.TICKET_TYPES), "priorities": store.PRIORITIES}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args) -> None:
        return

    def _send(self, code: int, body: bytes, content_type: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, payload) -> None:
        self._send(code, json.dumps(payload, ensure_ascii=False).encode())

    def do_GET(self) -> None:  # noqa: N802
        parts = self.path.strip("/").split("/")
        try:
            if self.path in ("/", "/index.html"):
                self._send(200, VIEWER.read_bytes(), "text/html")
            elif self.path == "/api/board":
                self._json(200, board_payload())
            elif len(parts) == 4 and parts[:2] == ["api", "tasks"] and parts[3] == "context":
                self._json(200, {"context": store.task_context(parts[2])})
            else:
                self._json(404, {"error": "not found"})
        except TicketError as error:
            self._json(404, {"error": str(error)})

    def _body(self) -> dict | None:
        """The JSON body of a write request, or None after answering with an error. A write is accepted only from this
        page: local Host (no DNS rebinding), same Origin when sent, and JSON content type (forces a CORS preflight).
        The body is always read first, so an early refusal is not turned into a connection reset."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            self._json(413, {"error": "request too large"})
            return None
        raw = self.rfile.read(length)
        if not LOCAL_HOST.match(self.headers.get("Host", "")):
            self._json(403, {"error": "forbidden host"})
        elif self.headers.get("Origin") and not LOCAL_HOST.match(self.headers["Origin"].split("://", 1)[-1]):
            self._json(403, {"error": "forbidden origin"})
        elif not self.headers.get("Content-Type", "").startswith("application/json"):
            self._json(415, {"error": "send application/json"})
        else:
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                self._json(400, {"error": "invalid JSON"})
                return None
            if isinstance(body, dict):
                return body
            self._json(400, {"error": "expected a JSON object"})
        return None

    def do_POST(self) -> None:  # noqa: N802
        body = self._body()
        if body is None:
            return
        try:
            if self.path == "/api/tickets":
                self._json(201, create_from_body(body))
            else:
                self._json(404, {"error": "not found"})
        except TicketError as error:
            self._json(400, {"error": str(error)})

    def do_PATCH(self) -> None:  # noqa: N802
        parts = self.path.strip("/").split("/")
        body = self._body()
        if body is None:
            return
        try:
            if len(parts) == 3 and parts[:2] == ["api", "tickets"]:
                fields = {k: v for k, v in body.items() if k in ("status", "priority", "title")}
                if fields.get("status") in ("dev", "review"):
                    raise TicketError("dev/review are computed from the sub-tasks")
                store.update_ticket(parts[2], log="edited from board", **fields)
            elif len(parts) == 3 and parts[:2] == ["api", "tasks"]:
                fields = {k: v for k, v in body.items() if k in ("status",)}
                store.update_task(parts[2], log="edited from board", **fields)
            else:
                self._json(404, {"error": "not found"})
                return
            self._json(200, {"ok": True})
        except (TicketError, ValueError) as error:
            self._json(400, {"error": str(error)})


def serve(port: int, open_browser: bool = True) -> None:
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        raise SystemExit(f"port {port} is already in use, probably by a ticket board that is still running "
                         f"(an old one shows the old page).\n"
                         f"  find it:      lsof -nP -iTCP:{port} -sTCP:LISTEN\n"
                         f"  stop it:      kill <PID>\n"
                         f"  or use another port: ./ag ticket serve --port {port + 1}") from None
    url = f"http://127.0.0.1:{port}"
    print(f"ticket board on {url}  (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
