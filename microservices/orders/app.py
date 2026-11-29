"""Orders HTTP service and reservation adapter wiring."""

import argparse
import os
import signal
import sqlite3
import sys
from pathlib import Path
from threading import Lock

# IDEs can launch this file as a script instead of as a package module.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from workshop_core.common import DATA, INVENTORY_URL, RESET_ENABLED, Handler, LocalServer, Span, call, load_openapi
from workshop_core.orders import Orders


def serve(port, inventory_url, checkpoint, host="127.0.0.1"):
    if checkpoint:
        from microservices.orders.checkpoint_client import reserve
    else:
        from microservices.orders.starter_client import reserve

    store = Orders(DATA / "orders.sqlite", lambda payload, span, slow: reserve(inventory_url, payload, span, slow))
    writes = Lock()

    class OrdersHandler(Handler):
        openapi_document = load_openapi(__file__)

        def do_GET(self):
            if self.path == "/health":
                return self.reply(200, {"service": "orders", "pid": os.getpid(), "reset_enabled": RESET_ENABLED})
            super().do_GET()

        def do_POST(self):
            if self.path == "/reset":
                if not self.confirm_reset():
                    return
                with writes:
                    result = self.reset_checkout()
                return self.reply(*result)

            if self.path != "/checkout":
                return self.reply(404, {"error": "not_found"})
            payload = self.reservation_payload()
            if payload is not None:
                with writes:
                    if store.reset_pending():
                        result = (409, {"error": "reset_incomplete"})
                    else:
                        result = store.checkout(payload, Span.start(), self.headers.get("X-Lab-Delay") == "1")
                self.reply(*result)

        def reset_checkout(self):
            # Keep checkout paused after an uncertain reset, even across a restart.
            try:
                first_attempt = store.start_reset()
                status, body = call(inventory_url + "/reset", {"confirm": True}, timeout=8)
                if status == 200 and body == {"status": "reset"}:
                    store.finish_reset()
                    return 200, {"status": "reset"}
                if first_attempt and status in (403, 404):
                    store.finish_reset(clear_orders=False)
            except (OSError, ValueError, sqlite3.Error):
                pass
            return 503, {"error": "reset_incomplete"}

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
    adapters = parser.add_mutually_exclusive_group()
    adapters.add_argument("--checkpoint", action="store_true", help="use the working reservation adapter (default)")
    adapters.add_argument("--starter", dest="checkpoint", action="store_false", help="use the adapter for the lab exercise")
    parser.set_defaults(checkpoint=True)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    serve(args.port, args.inventory_url.rstrip("/"), args.checkpoint, args.host)
