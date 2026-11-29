"""Participant commands and repeatable acceptance checks."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workshop_core.common import DATA, INVENTORY_URL, ORDERS_URL, Span, call


def print_result(status, body):
    print(f"HTTP {status}  {json.dumps(body, ensure_ascii=False)}")


def baseline_demo():
    from monolith.app import create_checkout

    payload = {"order_id": "baseline-01", "sku": "CAP", "quantity": 2}
    with TemporaryDirectory(prefix="checkout-baseline-") as directory:
        orders, inventory = create_checkout(Path(directory), inventory_service="baseline-inventory")
        print(f"One process | CAP before: {inventory.remaining('CAP')}")
        status, body = orders.checkout(payload, Span.start())
        print(f"Checkout: {body['status']} | CAP after: {inventory.remaining('CAP')}")
        if status != 200 or body["status"] != "confirmed" or inventory.remaining("CAP") != 8:
            raise RuntimeError("Baseline checkout failed")


def trace(order_id):
    events = []
    for service in ("orders", "inventory"):
        path = DATA / f"{service}.jsonl"
        if path.exists():
            with path.open() as handle:
                events.extend(json.loads(row) for row in handle if row.endswith("\n"))
    matches = sorted((event for event in events if event["order_id"] == order_id), key=lambda e: e["time_ns"])
    if not matches:
        print(f"No trace events for {order_id}. Check the order ID and lab data directory.")
        return
    origins = {}
    print(f"Events for {order_id}")
    for event in matches:
        trace_id, at = event["trace_id"], event["time_ns"]
        origin = origins.setdefault(trace_id, at)
        print(f"{(at-origin)/1e6:7.1f}ms  {event['service']:<10} {event['event']:<31}"
              f"  trace={trace_id}  span={event['span_id']}  parent={event['parent_id'] or '-'}")


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def contract(inventory_url):
    url = inventory_url + "/reservations"
    order = {"order_id": "contract-reserve", "sku": "CONTRACT", "quantity": 1}
    status, saved = call(url, order)
    require(status == 200 and all(saved.get(k) == v for k, v in order.items())
            and saved.get("decision") == "reserved", "Reservation response violated the contract")
    print("PASS  reservation fields and reserved decision")

    stock_url = inventory_url + "/stock/CONTRACT"
    status, before = call(stock_url)
    require(status == 200, "Contract stock endpoint did not respond")
    status, replay = call(url, order)
    require(status == 200 and saved == replay, "Replay returned a different reservation decision")
    status, after = call(stock_url)
    require(status == 200 and before["available"] == after["available"], "Replay decremented stock again")
    print("PASS  same-key replay preserves the decision and stock")

    status, declined = call(url, {**order, "order_id": "contract-decline", "quantity": 999})
    require(status == 200 and declined.get("decision") == "declined", "Insufficient stock should be declined")
    print("PASS  insufficient-stock decision")

    status, conflict = call(url, {**order, "quantity": 2})
    require(status == 409 and conflict.get("error") == "order_id_conflict", "Key reuse should return 409")
    print("PASS  conflicting payload under the same key")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders-url", default=ORDERS_URL)
    parser.add_argument("--inventory-url", default=INVENTORY_URL)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("baseline", help="run the in-process checkout on fresh temporary data")
    purchase = commands.add_parser("checkout", help="submit or retry an order")
    purchase.add_argument("order_id")
    purchase.add_argument("--qty", type=int, default=2)
    purchase.add_argument("--slow", action="store_true")
    stock = commands.add_parser("stock", help="read the stock quantity from Inventory")
    stock.add_argument("sku", nargs="?", default="CAP")
    tracing = commands.add_parser("trace", help="view Orders and Inventory events for one order")
    tracing.add_argument("order_id")
    commands.add_parser("health", help="show the two service versions and process IDs")
    commands.add_parser("contract", help="run the prepared Inventory HTTP checks")
    args = parser.parse_args()
    orders_url = args.orders_url.rstrip("/")
    inventory_url = args.inventory_url.rstrip("/")

    try:
        if args.command == "baseline":
            baseline_demo()
        elif args.command == "checkout":
            payload = {"order_id": args.order_id, "sku": "CAP", "quantity": args.qty}
            print_result(*call(orders_url + "/checkout", payload, {"X-Lab-Delay": "1" if args.slow else "0"}))
        elif args.command == "stock":
            print_result(*call(inventory_url + "/stock/" + quote(args.sku, safe="")))
        elif args.command == "trace":
            trace(args.order_id)
        elif args.command == "health":
            for url in (orders_url, inventory_url):
                print_result(*call(url + "/health"))
        elif args.command == "contract":
            contract(inventory_url)
    except (URLError, TimeoutError) as error:
        sys.exit(f"Could not reach a lab service. Check the terminals and ports. {error}")
    except RuntimeError as error:
        sys.exit(f"FAIL  {error}")


if __name__ == "__main__":
    main()
