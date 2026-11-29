# Inventory extraction lab

**37 minutes in pairs.** Extract stock reservation from a Python checkout application. Verify that Orders keeps working across a compatible Inventory release. Then simulate a timeout after Inventory commits and recover the order without decrementing stock twice.

## Before the workshop

1. Open the workshop project in your editor.
2. Open three terminals at the project root. Run `python3 --version` and use Python 3.10 or newer. On Windows, substitute `py -3` for `python3` below.
3. Run `python3 inventory-lab/lab.py baseline`. You should see a confirmed checkout and CAP stock go from 10 to 8 in temporary data. There are no packages to install.

The separate services use local ports 8765 and 8766. Keep the terminals in the same folder because they share the location of the local lab data and trace files. To repeat the full exercise with fresh data, use a fresh copy of the lab in a different folder.

## Plan the extraction with Codex · 7 minutes before the lab

Open `microservices/orders/app.py`, `microservices/inventory/app.py`, and `microservices/orders/starter_client.py` in the workspace. Ask Codex:

> Propose the smallest change that sends stock reservations over HTTP while keeping stock writes in Inventory. Identify three failure scenarios and the evidence you would expect for each. Include a timeout after Inventory commits. List your assumptions and wait for us to review the plan before editing.

Check who writes each database. Pick a failure and agree on what you expect to see. Partners without Codex can answer the same prompt together.

## 1. Baseline · 5 minutes

Run `python3 inventory-lab/lab.py baseline` from terminal C. In `monolith/app.py`, find `create_checkout()` and follow its direct call to `Inventory.reserve()`. Identify the two module-owned data files. In the extracted design, only the Inventory process opens the Inventory database.

## 2. Wire Orders to Inventory · 12 minutes

Start Inventory in terminal A.

```sh
python3 -m microservices.inventory.app
```

Open `microservices/orders/starter_client.py`. In `reserve()`, replace the placeholder with a call to `POST /reservations`. Use the supplied `call()` helper, payload, headers, and `RESERVE_TIMEOUT`. The helper sends POST when given a payload and returns `(status, body)` for HTTP responses. The supplied `traceparent` header connects the Orders call span to Inventory.

Handle `TimeoutError` as `InventoryUnavailable(504)`. For `URLError`, check `error.reason` for a wrapped timeout. Map other connection failures to `InventoryUnavailable(503)`. Log the timeout or response on the child span so it appears in the trace. Orders catches these exceptions and retains the pending order.

Start Orders in terminal B after saving the adapter. If you edit it again, restart this terminal's service to load the changes.

```sh
python3 -m microservices.orders.app --starter
```

Use terminal C to verify normal checkout.

```sh
python3 inventory-lab/lab.py checkout order-01
python3 inventory-lab/lab.py stock
```

Expect HTTP 200 with `status: confirmed` and CAP stock of 8 on fresh data. A 501 means the placeholder is still running. If you reach the timebox before you finish the adapter, restart Orders without `--starter` to use the working adapter and retry the same order. The `microservices/orders/checkpoint_client.py` file also shows the completed exercise.

## 3. Release Inventory independently · 8 minutes

1. Run `python3 inventory-lab/lab.py health` in terminal C and record both process IDs and the Inventory release.
2. In terminal A only, press Ctrl+C and run `python3 -m microservices.inventory.app --version v2`. This simulates deploying a compatible Inventory release using the same data.
3. In terminal C, run `python3 inventory-lab/lab.py health` again. Orders should have the same process ID, and Inventory should report `v2` and a new process ID.
4. Run `python3 inventory-lab/lab.py checkout release-01 --qty 1`. Use this new order ID so the request reaches Inventory. Expect another confirmed checkout and CAP stock of 7 on fresh data.

## 4. Observe a timeout after commit · 5 minutes

Switch driver and reviewer. From terminal C, read stock and submit a new order with a delayed response.

```sh
python3 inventory-lab/lab.py stock
python3 inventory-lab/lab.py checkout order-02 --slow
python3 inventory-lab/lab.py stock
python3 inventory-lab/lab.py trace order-02
```

Inventory commits the reservation and delays its response for 1.5 seconds. Orders waits up to 0.5 seconds and should return HTTP 504 with `status: pending`. CAP stock should already have fallen by 2. In the trace output, compare `reservation_committed` and the Orders timeout events. They share a trace ID. On subsequent rehearsals with reused data, choose a fresh order ID for this step and keep it for the retry.

## 5. Retry and verify the contract · 7 minutes

```sh
python3 inventory-lab/lab.py checkout order-02
python3 inventory-lab/lab.py stock
python3 inventory-lab/lab.py trace order-02
python3 inventory-lab/lab.py contract
```

Use the same order ID, SKU, and quantity. Expect a confirmed order, no further drop in stock, and a `reservation_replayed` event on the retry. The retry has its own trace ID, while the order ID connects both attempts. Add a note to your worksheet that records stock before the fault, after the fault, and after the retry. On fresh data those values are **7, 5, 5**.

The prepared HTTP checks verify the reserved response, replay without another stock write, a business decline for insufficient stock, and a 409 for the same key with a different payload. They use the separate CONTRACT SKU so they leave the checkout example intact.

## Decision worksheet

| Evidence | Your observation |
|---|---|
| Release independence | Which process, API, and data changed during the release? |
| Reliability | What did the trace show that a 504 alone could not tell you? |
| Consistency | How long did Orders and Inventory disagree about this checkout? |
| Operational work | Who would own service health, compatible releases, alerts, and recovery? |

Complete this sentence. “We would **keep the monolith / retain the extraction / revisit later** because **[lab observation]**. We would change that decision if **[project condition]**.”

Stop the two services with Ctrl+C when finished. The local exercise uses SQLite and lightweight JSON trace events with W3C trace context. Its trace files live in `.lab`.
