"""Local web board for tickets and sub-tasks (stdlib only, binds to 127.0.0.1)."""
from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import store
from store import TicketError

VIEWER = Path(__file__).with_name("viewer.html")


def board_payload() -> dict:
    tickets = []
    for ticket in store.load_all():
        done, total = ticket.progress()
        tickets.append({**ticket.ordered(), "status": ticket.status(), "stored_status": ticket.data.get("status"),
                        "progress": [done, total], "folder": store.rel(ticket.folder)})
    return {"tickets": tickets, "ticket_statuses": store.TICKET_STATUSES, "manual_statuses": store.MANUAL_STATUSES,
            "task_statuses": store.TASK_STATUSES, "problems": store.validate()}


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

    def do_PATCH(self) -> None:  # noqa: N802
        parts = self.path.strip("/").split("/")
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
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
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"ticket board on {url}  (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
