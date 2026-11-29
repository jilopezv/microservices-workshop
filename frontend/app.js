const element = (id) => document.getElementById(id);
const form = element("checkout");
const orderId = element("order-id");
const quantity = element("quantity");
const slowResponse = element("slow-response");
const refreshButton = element("refresh");
const retryButton = element("retry");
const modeSelector = element("checkout-mode");
const resetButton = element("reset-demo");
const resetDialog = element("reset-dialog");
const resetStatus = element("reset-status");

const backends = {
  microservices: {
    checkout: "/api/orders/checkout",
    reset: "/api/orders/reset",
    inventory: "/api/inventory",
    name: "Inventory",
    label: "Microservices",
    detail: "Orders calls Inventory over HTTP.",
  },
  monolith: {
    checkout: "/api/monolith/checkout",
    reset: "/api/monolith/reset",
    inventory: "/api/monolith",
    name: "Monolith",
    label: "Monolith",
    detail: "Orders and Inventory run in one process.",
  },
};

const checkoutResults = {};
let mode = modeSelector.value;
let busy = false;
let inventoryRequest = 0;

async function fetchInventory() {
  const request = ++inventoryRequest;
  const { inventory, name } = backends[mode];
  const needsOrders = mode === "microservices";
  refreshButton.disabled = true;
  const status = element("inventory-error");
  try {
    const [stock, health, orders] = await Promise.all([
      fetch(`${inventory}/stock/CAP`, { cache: "no-store" }),
      fetch(`${inventory}/health`, { cache: "no-store" }),
      needsOrders ? fetch("/api/orders/health", { cache: "no-store" })
        .then(response => response.ok ? response.json() : null)
        .catch(() => null) : null,
    ]);
    if (!stock.ok || !health.ok) throw new Error("Inventory is unavailable");
    const [item, service] = await Promise.all([stock.json(), health.json()]);
    if (request !== inventoryRequest) return;
    element("stock").textContent = item.available;
    element("release-note").textContent = service.release_note;
    element("release").textContent = service.release;
    status.hidden = true;
    resetButton.hidden = service.reset_enabled !== true || (needsOrders && orders?.reset_enabled !== true);
  } catch {
    if (request !== inventoryRequest) return;
    element("stock").textContent = "—";
    element("release-note").textContent = "Unavailable";
    element("release").textContent = "";
    status.textContent = `${name} is unavailable. Refresh after it starts.`;
    status.hidden = false;
    resetButton.hidden = true;
  } finally {
    if (request === inventoryRequest) refreshButton.disabled = false;
  }
}

function showResult({ state = "ready", title = "Ready for checkout", order = "", status, trace, message, retry } = {}) {
  const result = element("result");
  result.textContent = title;
  result.dataset.status = state;
  element("result-order").textContent = order;
  element("result-http").textContent = status ? `HTTP ${status}` : "No response";
  element("result-trace").textContent = trace || "—";
  element("result-details").hidden = !order;
  element("result-message").textContent = message || "";
  element("result-message").hidden = !message;
  retryButton.hidden = !retry;
}

function showMode() {
  const backend = backends[mode];
  element("release-label").textContent = `${backend.name} release`;
  element("mode-detail").textContent = `${backend.detail} Each mode has its own stock and orders.`;
  element("timeout-option").hidden = mode === "monolith";
  slowResponse.checked = false;
  element("stock").textContent = "—";
  element("release-note").textContent = "Loading…";
  element("release").textContent = "";
  element("inventory-error").hidden = true;
  resetButton.hidden = true;
  resetStatus.hidden = true;
  showResult(checkoutResults[mode]);
  void fetchInventory();
}

function setBusy(value) {
  busy = value;
  modeSelector.disabled = value;
  element("inputs").disabled = value;
  element("submit").disabled = value;
  retryButton.disabled = value;
  resetButton.disabled = value;
}

async function resetDemo() {
  if (busy) return;
  const selectedMode = mode;
  const backend = backends[selectedMode];
  setBusy(true);
  resetStatus.hidden = false;
  resetStatus.dataset.error = "false";
  resetStatus.textContent = `Resetting ${backend.label} demo data…`;
  try {
    const response = await fetch(backend.reset, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirm: true }),
    });
    if (!response.ok || (await response.json()).status !== "reset") throw new Error("Reset failed");
    delete checkoutResults[selectedMode];
    form.reset();
    orderId.setCustomValidity("");
    showResult();
    resetStatus.textContent = `${backend.label} demo data reset.`;
  } catch {
    resetStatus.dataset.error = "true";
    resetStatus.textContent = `${backend.label} reset did not finish. Try the reset again before placing another order.`;
  } finally {
    await fetchInventory();
    setBusy(false);
  }
}

async function submitOrder(order, simulateTimeout) {
  if (busy) return;
  const selectedMode = mode;
  setBusy(true);
  resetStatus.hidden = true;
  showResult({ title: "Waiting for checkout" });

  let status;
  let result;
  try {
    const response = await fetch(backends[selectedMode].checkout, {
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

    const details = { order: order.order_id, status, trace: data.trace_id };
    if (data.status === "confirmed") {
      result = { ...details, state: "confirmed", title: "Confirmed" };
    } else if (data.status === "declined") {
      result = { ...details, state: "declined", title: "Declined",
        message: "Inventory could not reserve the requested quantity." };
    } else if (status === 501 && data.status === "pending") {
      result = { ...details, state: "error", title: "Lab adapter incomplete", retry: order,
        message: "Finish the starter adapter or restart Orders with the checkpoint adapter, then retry this order." };
    } else if (data.status === "pending" || status >= 500) {
      result = { ...details, state: "pending", title: "Pending", retry: order,
        message: "The reservation outcome is uncertain. Retry with the same order ID and quantity." };
    } else if (data.error === "reset_incomplete") {
      result = { ...details, state: "error", title: "Reset incomplete",
        message: "Finish resetting the demo data before placing another order." };
    } else {
      const message = status === 409 ? "This order ID already has a different quantity." : "Check the order ID and quantity.";
      result = { ...details, state: "error", title: "Checkout unsuccessful", message };
    }
  } catch {
    result = { state: "pending", title: "Pending", order: order.order_id, status, retry: order,
      message: "Checkout did not return a usable response. Retry with the same order ID and quantity." };
  } finally {
    checkoutResults[selectedMode] = result;
    showResult(result);
    setBusy(false);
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
  void submitOrder({ order_id: id, sku: "CAP", quantity: quantity.valueAsNumber },
    mode === "microservices" && slowResponse.checked);
});
retryButton.addEventListener("click", () => {
  const pendingOrder = checkoutResults[mode]?.retry;
  if (!pendingOrder) return;
  orderId.value = pendingOrder.order_id;
  orderId.setCustomValidity("");
  quantity.value = pendingOrder.quantity;
  slowResponse.checked = false;
  void submitOrder(pendingOrder, false);
});
modeSelector.addEventListener("change", () => {
  mode = modeSelector.value;
  showMode();
});
refreshButton.addEventListener("click", fetchInventory);
resetButton.addEventListener("click", () => {
  resetDialog.returnValue = "";
  element("reset-description").textContent =
    `This clears ${backends[mode].label} orders and reservations and restores CAP and CONTRACT stock to 10 units each.`;
  resetDialog.showModal();
});
resetDialog.addEventListener("close", () => {
  if (resetDialog.returnValue === "reset") void resetDemo();
});
showMode();
