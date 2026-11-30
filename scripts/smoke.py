"""Check a checkout, a timeout after commit and a safe retry through the gateway."""

import argparse
import sys
import time
from pathlib import Path
from urllib.error import URLError
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workshop_core.common import LOCAL_HTTP, call


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def wait_for_service(base_url, route, service):
    # NGINX resolves upstream names at runtime and can briefly answer 502
    # for a service that started after the gateway.
    for _ in range(30):
        try:
            status, health = call(f"{base_url}/api/{route}/health", timeout=2)
            if status == 200 and health.get("service") == service:
                return health
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError(f"{service} did not become ready through the gateway")


def wait_for_gateway(base_url):
    health = wait_for_service(base_url, "inventory", "inventory")
    wait_for_service(base_url, "orders", "orders")
    return health


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--release")
    args = parser.parse_args()
    base_url = args.url.rstrip("/")
    health = wait_for_gateway(base_url)
    if args.release is not None:
        require(health["release"] == args.release, f"Unexpected release: {health['release']}")
    with LOCAL_HTTP.open(base_url + "/", timeout=3) as page:
        require(b'id="checkout"' in page.read(), "Checkout frontend is missing")

    stock_url = base_url + "/api/inventory/stock/CAP"
    checkout_url = base_url + "/api/orders/checkout"

    def stock():
        status, body = call(stock_url)
        require(status == 200, "Stock endpoint is unavailable")
        return body["available"]

    initial = stock()
    require(initial >= 4, "The smoke test needs four available CAP units")
    key = uuid4().hex[:8]
    order = {"order_id": f"smoke-{key}", "sku": "CAP", "quantity": 2}
    status, result = call(checkout_url, order)
    require((status, result.get("status"), stock()) == (200, "confirmed", initial - 2), "First checkout failed")

    retry_order = {**order, "order_id": f"smoke-retry-{key}"}
    status, result = call(checkout_url, retry_order, {"X-Lab-Delay": "1"})
    require((status, result.get("status"), stock()) == (504, "pending", initial - 4), "Expected a post-commit timeout")
    require(bool(result.get("trace_id")), "Timeout response is missing a trace ID")

    status, result = call(checkout_url, retry_order)
    require((status, result.get("status"), stock()) == (200, "confirmed", initial - 4), "Retry changed stock twice")
    print(f"PASS checkout, timeout and retry. Inventory release {health['release']}.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, URLError, ValueError) as error:
        sys.exit(f"FAIL {error}")
