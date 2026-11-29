const { test, expect } = require("@playwright/test");

test("checkout modes keep stock and pending retries separate", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Inventory reservation" })).toBeVisible();

  const stock = page.locator("#stock");
  const mode = page.getByRole("combobox", { name: "Checkout mode" });
  await expect(mode).toHaveValue("microservices");
  await expect(stock).toHaveText(/^\d+$/);
  const initialStock = Number(await stock.textContent());
  expect(initialStock).toBeGreaterThanOrEqual(2);
  await expect(page.locator("#release-note")).not.toHaveText("Loading…");

  const orderPrefix = `playwright-${Date.now()}`;
  const pendingId = `${orderPrefix}-timeout`;
  const result = page.locator("#result");
  const response = page.locator("#result-http");
  const retry = page.getByRole("button", { name: "Retry same order" });
  const timeout = page.getByLabel("Simulate a timeout after reservation");

  await page.getByLabel("Order ID").fill(`${orderPrefix}-confirmed`);
  await page.getByLabel("Quantity").fill("1");
  await page.getByRole("button", { name: "Place order" }).click();
  await expect(result).toHaveText("Confirmed");
  await expect(response).toHaveText("HTTP 200");
  await expect(stock).toHaveText(String(initialStock - 1));

  await page.getByLabel("Order ID").fill(pendingId);
  await page.getByLabel("Quantity").fill("1");
  await timeout.check();
  await page.getByRole("button", { name: "Place order" }).click();
  await expect(result).toHaveText("Pending");
  await expect(response).toHaveText("HTTP 504");
  await expect(stock).toHaveText(String(initialStock - 2));

  await mode.selectOption("monolith");
  await expect(page.getByText("Workshop monolith")).toBeVisible();
  await expect(stock).toHaveText(/^\d+$/);
  const monolithStock = Number(await stock.textContent());
  expect(monolithStock).toBeGreaterThanOrEqual(2);
  await expect(timeout).toBeHidden();
  await expect(retry).toBeHidden();

  // The same order ID can use a different quantity in the other backend.
  await page.getByLabel("Order ID").fill(pendingId);
  await page.getByLabel("Quantity").fill("2");
  await page.getByRole("button", { name: "Place order" }).click();
  await expect(result).toHaveText("Confirmed");
  await expect(response).toHaveText("HTTP 200");
  await expect(stock).toHaveText(String(monolithStock - 2));

  await mode.selectOption("microservices");
  await expect(result).toHaveText("Pending");
  await expect(page.locator("#result-order")).toHaveText(pendingId);
  await expect(stock).toHaveText(String(initialStock - 2));
  await expect(timeout).not.toBeChecked();

  const stockRefresh = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/inventory/stock/CAP");
  await retry.click();
  await expect(result).toHaveText("Confirmed");
  await expect(response).toHaveText("HTTP 200");
  await expect(page.locator("#result-trace")).toHaveText(/^[0-9a-f]{32}$/);
  expect(await (await stockRefresh).json()).toMatchObject({ available: initialStock - 2 });
  await expect(stock).toHaveText(String(initialStock - 2));

  await mode.selectOption("monolith");
  await expect(stock).toHaveText(String(monolithStock - 2));
});

test("reset restores only the selected mode and lets an order ID be reused", async ({ page }) => {
  await page.goto("/");
  const mode = page.getByRole("combobox", { name: "Checkout mode" });
  const stock = page.locator("#stock");
  const result = page.locator("#result");
  const reset = page.getByRole("button", { name: "Reset demo data" });
  const confirm = page.getByRole("dialog");
  const orderId = page.getByLabel("Order ID");
  const quantity = page.getByLabel("Quantity");
  const placeOrder = page.getByRole("button", { name: "Place order" });
  const key = `reset-test-${Date.now()}`;

  async function resetSelected(label) {
    await reset.click();
    await expect(confirm).toContainText(label);
    await confirm.getByRole("button", { name: "Reset data", exact: true }).click();
    await expect(page.locator("#reset-status")).toHaveText(`${label} demo data reset.`);
    await expect(stock).toHaveText("10");
    await expect(result).toHaveText("Ready for checkout");
  }

  await resetSelected("Microservices");
  await orderId.fill(key);
  await page.getByLabel("Simulate a timeout after reservation").check();
  await placeOrder.click();
  await expect(result).toHaveText("Pending");
  await expect(stock).toHaveText("8");
  await reset.click();
  await confirm.getByRole("button", { name: "Cancel" }).click();
  await expect(result).toHaveText("Pending");
  await expect(stock).toHaveText("8");

  await mode.selectOption("monolith");
  await resetSelected("Monolith");
  await orderId.fill(key);
  await placeOrder.click();
  await expect(result).toHaveText("Confirmed");
  await expect(stock).toHaveText("8");
  await resetSelected("Monolith");

  await mode.selectOption("microservices");
  await expect(result).toHaveText("Pending");
  await expect(stock).toHaveText("8");
  await resetSelected("Microservices");
  await expect(page.getByRole("button", { name: "Retry same order" })).toBeHidden();
  await orderId.fill(key);
  await quantity.fill("1");
  await placeOrder.click();
  await expect(result).toHaveText("Confirmed");
  await expect(stock).toHaveText("9");

  await mode.selectOption("monolith");
  await expect(stock).toHaveText("10");
  await orderId.fill(key);
  await quantity.fill("1");
  await placeOrder.click();
  await expect(result).toHaveText("Confirmed");
  await expect(stock).toHaveText("9");
});
