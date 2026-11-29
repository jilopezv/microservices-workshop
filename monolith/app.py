"""Serve the workshop checkout with Orders and Inventory in one process."""

import argparse
import os
import signal
import sqlite3
from contextlib import closing
from threading import Lock

from workshop_core.common import DATA, RESET_ENABLED, Handler, LocalServer, Span, load_openapi
from workshop_core.inventory import Inventory, reset_inventory
from workshop_core.orders import Orders


def create_checkout(base_dir, *, inventory_service="monolith-inventory"):
    inventory = Inventory(base_dir / "inventory.sqlite")

    def reserve(payload, span, _slow):
        child = span.child()
        status, result, event = inventory.reserve(payload)
        child.log(inventory_service, event, payload["order_id"])
        return status, result

    return Orders(base_dir / "orders.sqlite", reserve), inventory


def serve(port, release, host):
    orders, inventory = create_checkout(DATA / "monolith")
    writes = Lock()

    class MonolithHandler(Handler):
        openapi_document = load_openapi(__file__)

        def do_GET(self):
            if self.path == "/health":
                return self.reply(200, {
                    "service": "monolith",
                    "release": release,
                    "release_note": "Workshop monolith",
                    "pid": os.getpid(),
                    "reset_enabled": RESET_ENABLED,
                })
            if self.path.startswith("/stock/"):
                sku = self.path.removeprefix("/stock/")
                available = inventory.remaining(sku)
                if available is not None:
                    return self.reply(200, {"sku": sku, "available": available})
            super().do_GET()

        def do_POST(self):
            if self.path == "/reset":
                if not self.confirm_reset():
                    return
                try:
                    with writes, closing(sqlite3.connect(orders.path)) as db, db:
                        db.execute("ATTACH DATABASE ? AS inventory", (str(inventory.path),))
                        db.execute("DELETE FROM orders")
                        reset_inventory(db, schema="inventory")
                except sqlite3.Error:
                    return self.reply(503, {"error": "reset_incomplete"})
                return self.reply(200, {"status": "reset"})

            if self.path != "/checkout":
                return self.reply(404, {"error": "not_found"})
            payload = self.reservation_payload()
            if payload is not None:
                with writes:
                    result = orders.checkout(payload, Span.start())
                self.reply(*result)

    with LocalServer((host, port), MonolithHandler) as server:
        print(f"Monolith {release} is listening on {port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--version", default=os.environ.get("LAB_RELEASE", "local"))
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    serve(args.port, args.version, args.host)
