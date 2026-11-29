"""Complete this adapter in the lab. The HTTP and trace helpers are provided."""

from urllib.error import URLError

from common import InventoryUnavailable, RESERVE_TIMEOUT, call


def reserve(base_url, payload, checkout_span, slow=False):
    span = checkout_span.child()
    key = payload["order_id"]
    span.log("orders", "inventory_call_started", key)
    headers = {"traceparent": span.header(), "X-Lab-Delay": "1" if slow else "0"}

    # TODO 1: POST payload to base_url + "/reservations" with call().
    # Supply headers and RESERVE_TIMEOUT. Return the (status, body) pair.
    # TODO 2: Raise InventoryUnavailable(504) for a timeout and
    # InventoryUnavailable(503) for other transport failures.
    # Log the outcome on this child span.
    raise NotImplementedError
