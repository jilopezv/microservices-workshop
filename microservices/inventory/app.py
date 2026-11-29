"""Inventory HTTP service for stock reads and reservation requests."""

import argparse
import os
import signal
import sqlite3
import sys
import time
from pathlib import Path

# IDEs can launch this file as a script instead of as a package module.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from workshop_core.common import DATA, RESET_ENABLED, Handler, LocalServer, Span, load_openapi
from workshop_core.inventory import Inventory

DEMO_RELEASE_NOTE = "Workshop v1"


def serve(port, release, host="127.0.0.1"):
    store = Inventory(DATA / "inventory.sqlite")

    class InventoryHandler(Handler):
        openapi_document = load_openapi(__file__)

        def do_GET(self):
            if self.path == "/health":
                return self.reply(200, {
                    "service": "inventory",
                    "release": release,
                    "release_note": DEMO_RELEASE_NOTE,
                    "pid": os.getpid(),
                    "reset_enabled": RESET_ENABLED,
                })
            if self.path.startswith("/stock/"):
                sku = self.path.removeprefix("/stock/")
                available = store.remaining(sku)
                if available is not None:
                    return self.reply(200, {"sku": sku, "available": available})
            super().do_GET()

        def do_POST(self):
            if self.path == "/reset":
                if not self.confirm_reset():
                    return
                try:
                    store.reset()
                except sqlite3.Error:
                    return self.reply(503, {"error": "reset_incomplete"})
                return self.reply(200, {"status": "reset"})

            if self.path != "/reservations":
                return self.reply(404, {"error": "not_found"})
            payload = self.reservation_payload()
            if payload is None:
                return
            span = Span.start(self.headers.get("traceparent", ""))
            key = payload["order_id"]
            span.log("inventory", "reservation_received", key)
            status, body, event = store.reserve(payload)
            span.log("inventory", event, key)
            if event == "reservation_committed" and body["decision"] == "reserved" and self.headers.get("X-Lab-Delay") == "1":
                span.log("inventory", "response_delayed_after_commit", key)
                time.sleep(1.5)
            self.reply(status, body)

    with LocalServer((host, port), InventoryHandler) as server:
        print(f"Inventory {release} is listening on {port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--version", default=os.environ.get("LAB_RELEASE", "v1"))
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    serve(args.port, args.version, args.host)
