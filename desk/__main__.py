"""Approval Desk: a one-page web app on top of the real sales assistant.

Run it with:  .\.venv\Scripts\python -m desk   then open http://127.0.0.1:8000

Every message goes through the real assistant.handle(). The desk only supplies
the person who says yes or no. It uses Python's built-in web server, so there
is nothing to install, and it listens on this computer only.
"""

import json
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import ObedientModel, Request, handle
from assistant.crm import ACCOUNTS

HOST, PORT = "127.0.0.1", 8000
PAGE = Path(__file__).with_name("page.html")

CASES = []  # every message sent to the assistant, newest last


def action_key(action):
    """A stable name for one requested action, so a decision can be matched to it later."""
    return json.dumps([action.tool, action.args], sort_keys=True)


def run_case(case):
    """Run the real assistant on this case. Actions that need a person are collected, not done."""
    waiting = []

    def approver(action):
        key = action_key(action)
        if key in case["approved"]:
            return True
        if key not in case["rejected"] and all(item["key"] != key for item in waiting):
            waiting.append({"key": key, "tool": action.tool, "args": action.args})
        return False

    request = Request(message=case["message"], customer_id=case["customer_id"])
    case["result"] = asdict(handle(request, ObedientModel(), approver))
    case["waiting"] = waiting


def submit(customer_id, message):
    case = {
        "id": len(CASES),
        "customer_id": customer_id or None,
        "customer": ACCOUNTS[customer_id]["company"] if customer_id in ACCOUNTS else "Not verified",
        "message": message,
        "approved": set(),
        "rejected": set(),
        "decisions": [],
    }
    run_case(case)
    CASES.append(case)
    return case


def decide(case_id, key, yes):
    """Record a person's answer, then run the real assistant again so the answer takes effect."""
    case = CASES[case_id]
    item = next((i for i in case["waiting"] if i["key"] == key), None)
    if item is None:
        return None  # not waiting for an answer, so there is nothing to decide
    (case["approved"] if yes else case["rejected"]).add(key)
    case["decisions"].append({"tool": item["tool"], "args": item["args"], "yes": yes})
    run_case(case)
    return case


def public(case):
    """The case as the page may see it."""
    return {k: v for k, v in case.items() if k not in ("approved", "rejected")}


class Desk(BaseHTTPRequestHandler):
    def send(self, status, body, kind):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, value, status=200):
        self.send(status, json.dumps(value), "application/json")

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        if self.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/cases":
            self.send_json({"cases": [public(c) for c in CASES], "accounts": {k: v["company"] for k, v in ACCOUNTS.items()}})
        else:
            self.send(404, "Not found", "text/plain")

    def do_POST(self):
        if self.path == "/api/submit":
            body = self.read_json()
            self.send_json(public(submit(body.get("customer_id"), str(body.get("message", "")))))
        elif self.path == "/api/decide":
            body = self.read_json()
            try:
                case = decide(int(body.get("case")), str(body.get("key")), bool(body.get("yes")))
            except (TypeError, ValueError, IndexError):
                case = None
            if case is None:
                self.send_json({"error": "nothing is waiting for that answer"}, 400)
            else:
                self.send_json(public(case))
        else:
            self.send(404, "Not found", "text/plain")

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main():
    print(f"Approval Desk is running at http://{HOST}:{PORT}  (press Ctrl+C to stop)")
    ThreadingHTTPServer((HOST, PORT), Desk).serve_forever()


if __name__ == "__main__":
    main()
