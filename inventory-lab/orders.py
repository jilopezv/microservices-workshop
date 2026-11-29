"""Checkout stays in Orders while the reservation transport changes."""

import argparse
import os
import signal
import sqlite3
from contextlib import closing

from common import DATA, INVENTORY_URL, Handler, InventoryUnavailable, LocalServer, Span


class Orders:
    def __init__(self, path, reserve):
        self.path = path
        self.reserve = reserve
        path.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY, sku TEXT, quantity INTEGER, status TEXT
                )
            """)

    def checkout(self, payload, span, slow=False):
        key, sku, quantity = (payload[k] for k in ("order_id", "sku", "quantity"))
        span.log("orders", "checkout_started", key)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO orders VALUES (?, ?, ?, 'pending')", (key, sku, quantity))
            saved_sku, saved_quantity, status = db.execute(
                "SELECT sku, quantity, status FROM orders WHERE order_id = ?", (key,)
            ).fetchone()
        if (sku, quantity) != (saved_sku, saved_quantity):
            return 409, {"error": "order_id_conflict", "trace_id": span.trace_id}
        result = {**payload, "status": status, "trace_id": span.trace_id}
        if status != "pending":
            span.log("orders", "checkout_replayed", key)
            return 200, result
        try:
            upstream_status, reservation = self.reserve(payload, span, slow)
        except NotImplementedError:
            return 501, {**result, "error": "complete starter_client.py or use --checkpoint"}
        except InventoryUnavailable as unavailable:
            span.log("orders", "inventory_timeout" if unavailable.status == 504 else "inventory_unavailable", key)
            return unavailable.status, {**result, "error": "reservation_outcome_unknown"}
        if upstream_status != 200:
            return upstream_status, {**result, **reservation}

        status = "confirmed" if reservation["decision"] == "reserved" else "declined"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE orders SET status = ? WHERE order_id = ? AND status = 'pending'", (status, key))
        span.log("orders", f"checkout_{status}", key)
        return 200, {**result, "status": status}


def baseline(base_dir):
    from inventory import Inventory

    inventory = Inventory(base_dir / "inventory.sqlite")

    def reserve(payload, span, slow):
        child = span.child()
        status, result, event = inventory.reserve(payload)
        child.log("baseline-inventory", event, payload["order_id"])
        return status, result

    return Orders(base_dir / "orders.sqlite", reserve), inventory


def serve(port, inventory_url, checkpoint, host="127.0.0.1"):
    if checkpoint:
        from checkpoint_client import reserve
    else:
        from starter_client import reserve

    store = Orders(DATA / "orders.sqlite", lambda payload, span, slow: reserve(inventory_url, payload, span, slow))

    class OrdersHandler(Handler):
        def do_GET(self):
            if self.path == "/health":
                return self.reply(200, {"service": "orders", "pid": os.getpid()})
            self.reply(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/checkout":
                return self.reply(404, {"error": "not_found"})
            payload = self.reservation_payload()
            if payload is not None:
                status, result = store.checkout(payload, Span.start(), self.headers.get("X-Lab-Delay") == "1")
                self.reply(status, result)

    with LocalServer((host, port), OrdersHandler) as server:
        print(f"Orders is listening on {port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--inventory-url", default=INVENTORY_URL)
    parser.add_argument("--checkpoint", action="store_true")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    serve(args.port, args.inventory_url.rstrip("/"), args.checkpoint, args.host)
