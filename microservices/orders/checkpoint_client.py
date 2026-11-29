"""Working Inventory HTTP adapter for the facilitator checkpoint."""

from urllib.error import URLError

from workshop_core.common import InventoryUnavailable, RESERVE_TIMEOUT, call


def reserve(base_url, payload, checkout_span, slow=False):
    span = checkout_span.child()
    key = payload["order_id"]
    span.log("orders", "inventory_call_started", key)
    headers = {"traceparent": span.header(), "X-Lab-Delay": "1" if slow else "0"}
    try:
        status, body = call(base_url + "/reservations", payload, headers, timeout=RESERVE_TIMEOUT)
    except TimeoutError:
        span.log("orders", "inventory_call_timed_out", key)
        raise InventoryUnavailable(504) from None
    except URLError as error:
        timed_out = isinstance(error.reason, TimeoutError)
        span.log("orders", "inventory_call_timed_out" if timed_out else "inventory_call_failed", key)
        raise InventoryUnavailable(504 if timed_out else 503) from error
    span.log("orders", f"inventory_http_{status}", key)
    return status, body
