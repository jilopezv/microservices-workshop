const element = (id) => document.getElementById(id);
const form = element("checkout");
const orderId = element("order-id");
const quantity = element("quantity");
const slowResponse = element("slow-response");
const refreshButton = element("refresh");
const retryButton = element("retry");

let pendingOrder;
let sending = false;
let inventoryRequest = 0;

async function fetchInventory() {
  const request = ++inventoryRequest;
  refreshButton.disabled = true;
  const status = element("inventory-error");
  try {
    const [stock, health] = await Promise.all([
      fetch("/api/inventory/stock/CAP", { cache: "no-store" }),
      fetch("/api/inventory/health", { cache: "no-store" }),
    ]);
    if (!stock.ok || !health.ok) throw new Error("Inventory is unavailable");
    const [item, service] = await Promise.all([stock.json(), health.json()]);
    if (request !== inventoryRequest) return;
    element("stock").textContent = item.available;
    element("release-note").textContent = service.release_note;
    element("release").textContent = service.release;
    status.hidden = true;
  } catch {
    if (request !== inventoryRequest) return;
    element("stock").textContent = "—";
    element("release-note").textContent = "Unavailable";
    element("release").textContent = "";
    status.textContent = "Inventory is temporarily unavailable. Refresh after it starts.";
    status.hidden = false;
  } finally {
    if (request === inventoryRequest) refreshButton.disabled = false;
  }
}

function showResult(state, title, order, status, trace, message) {
  const result = element("result");
  result.textContent = title;
  result.dataset.status = state;
  element("result-order").textContent = order;
  element("result-http").textContent = status ? `HTTP ${status}` : "No response";
  element("result-trace").textContent = trace || "—";
  element("result-details").hidden = !order;
  element("result-message").textContent = message || "";
  element("result-message").hidden = !message;
}

async function submitOrder(order, simulateTimeout) {
  if (sending) return;
  sending = true;
  element("inputs").disabled = true;
  element("submit").disabled = true;
  retryButton.hidden = true;
  showResult("ready", "Waiting for checkout");

  let status;
  try {
    const response = await fetch("/api/orders/checkout", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(simulateTimeout ? { "X-Lab-Delay": "1" } : {}),
      },
      body: JSON.stringify(order),
    });
    status = response.status;
    const data = response.headers.get("Content-Type")?.includes("application/json")
      ? await response.json()
      : {};

    if (data.status === "confirmed" || data.status === "declined") {
      pendingOrder = undefined;
      const confirmed = data.status === "confirmed";
      showResult(data.status, confirmed ? "Confirmed" : "Declined", order.order_id, status,
        data.trace_id, confirmed ? "" : "Inventory could not reserve the requested quantity.");
    } else if (data.status === "pending" || status >= 500) {
      pendingOrder = order;
      showResult("pending", "Pending", order.order_id, status, data.trace_id,
        "The reservation outcome is uncertain. Retry with the same order ID and quantity.");
    } else {
      pendingOrder = undefined;
      const message = status === 409 ? "This order ID already has a different quantity." : "Check the order ID and quantity.";
      showResult("error", "Checkout unsuccessful", order.order_id, status, data.trace_id, message);
    }
  } catch {
    pendingOrder = order;
    showResult("pending", "Pending", order.order_id, status, null,
      "Checkout did not return a usable response. Retry with the same order ID and quantity.");
  } finally {
    sending = false;
    element("inputs").disabled = false;
    element("submit").disabled = false;
    retryButton.hidden = !pendingOrder;
    void fetchInventory();
  }
}

orderId.addEventListener("input", () => orderId.setCustomValidity(""));
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const id = orderId.value.trim();
  if (!id) {
    orderId.setCustomValidity("Enter an order ID.");
    orderId.reportValidity();
    return;
  }
  void submitOrder({ order_id: id, sku: "CAP", quantity: quantity.valueAsNumber }, slowResponse.checked);
});
retryButton.addEventListener("click", () => {
  if (!pendingOrder) return;
  orderId.value = pendingOrder.order_id;
  orderId.setCustomValidity("");
  quantity.value = pendingOrder.quantity;
  slowResponse.checked = false;
  void submitOrder(pendingOrder, false);
});
refreshButton.addEventListener("click", fetchInventory);
void fetchInventory();
