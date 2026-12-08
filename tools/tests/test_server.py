"""The local web board can create tickets, and only accepts writes from its own page."""
import http.client
import json
import socket
import subprocess
import sys
import time
import unittest

from helpers import KitRepoTest, clean_env


class BoardServer(KitRepoTest):
    def setUp(self) -> None:
        super().setUp()
        self.set_tickets_config(claim_remote="off")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        code = (f"import sys; sys.path[:0] = ['tools/tickets', 'tools/agentic']\n"
                f"from server import serve; serve({self.port}, open_browser=False)")
        self.proc = subprocess.Popen([sys.executable, "-c", code], cwd=self.root, env=clean_env(),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.addCleanup(self.stop)
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            self.fail("board did not start")

    def stop(self) -> None:
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()

    def request(self, method: str, path: str, body=None, headers: dict | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        merged = {"Content-Type": "application/json", **(headers or {})}
        payload = body if isinstance(body, (str, bytes)) else json.dumps(body) if body is not None else None
        conn.request(method, path, payload, merged)
        response = conn.getresponse()
        data = json.loads(response.read() or b"{}")
        conn.close()
        return response.status, data

    def test_creates_a_feature_with_the_submitted_text(self):
        status, data = self.request("POST", "/api/tickets", {"type": "feature", "title": "Dark mode", "priority": "P1",
                                                              "description": "Users want a dark theme.", "labels": ["ui", " "]})
        self.assertEqual(status, 201, data)
        self.assertEqual(data["id"], "F-001")
        spec = (self.root / data["folder"] / "spec.md").read_text(encoding="utf-8")
        self.assertIn("Users want a dark theme.", spec)
        self.assertNotIn("<ID>", spec)
        board = self.request("GET", "/api/board")[1]
        ticket = board["tickets"][0]
        self.assertEqual((ticket["id"], ticket["priority"], ticket["labels"]), ("F-001", "P1", ["ui"]))
        self.assertEqual(self.ag_ticket("ticket", "validate").returncode, 0)

    def test_bug_report_lands_in_the_report_section_and_idea_start_is_honoured(self):
        _, bug = self.request("POST", "/api/tickets", {"type": "bug", "title": "Crash on rotate", "description": "It crashes."})
        text = (self.root / bug["folder"] / "bug.md").read_text(encoding="utf-8")
        self.assertIn("## Report\nIt crashes.", text)
        self.assertNotIn("<the report text", text)
        _, idea = self.request("POST", "/api/tickets", {"type": "feature", "title": "Maybe", "start": "idea"})
        self.assertTrue((self.root / idea["folder"] / "idea.md").is_file())
        self.assertIn("status: idea", (self.root / idea["folder"] / "ticket.yml").read_text(encoding="utf-8"))

    def test_invalid_input_is_refused_without_creating_anything(self):
        for body in ({"type": "feature", "title": "   "}, {"type": "epic", "title": "x"},
                     {"type": "feature", "title": "x", "priority": "P9"},
                     {"type": "feature", "title": "x", "description": "y" * 20001}):
            status, data = self.request("POST", "/api/tickets", body)
            self.assertEqual(status, 400, body)
            self.assertIn("error", data)
        self.assertEqual(self.request("POST", "/api/tickets", "[1]")[0], 400)
        self.assertEqual(self.request("POST", "/api/tickets", "not json")[0], 400)
        self.assertEqual(self.request("GET", "/api/board")[1]["tickets"], [])

    def test_writes_are_accepted_only_from_the_board_itself(self):
        ok = {"type": "feature", "title": "x"}
        self.assertEqual(self.request("POST", "/api/tickets", ok, {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("POST", "/api/tickets", ok, {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/api/tickets", ok, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request("PATCH", "/api/tickets/F-001", {"status": "plan"}, {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api/board")[1]["tickets"], [])
        same_origin = {"Origin": f"http://127.0.0.1:{self.port}"}
        self.assertEqual(self.request("POST", "/api/tickets", ok, same_origin)[0], 201)

    def test_starting_a_second_board_on_a_busy_port_explains_what_to_do(self):
        code = (f"import sys; sys.path[:0] = ['tools/tickets', 'tools/agentic']\n"
                f"from server import serve; serve({self.port}, open_browser=False)")
        second = subprocess.run([sys.executable, "-c", code], cwd=self.root, capture_output=True, text=True, env=clean_env())
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("already in use", second.stderr)
        self.assertIn("--port", second.stderr)
        self.assertNotIn("Traceback", second.stderr)

    def test_cli_new_accepts_a_description(self):
        self.ag_ticket("ticket", "new", "bug", "Crash", "--slug", "crash", "--description", "Steps: rotate the phone.")
        self.assertIn("Steps: rotate the phone.", (self.root / "tickets/B-001-crash/bug.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
