# Inventory extraction rehearsal {#workshop-rehearsal}

Start with a working monolith in the browser. Switch to the same checkout over HTTP, replace only Inventory, then recover a reservation after a timeout.

- **The gain.** Inventory can release on its own schedule while Orders keeps running.
- **The cost.** Orders needs a deadline, a trace and a safe retry when a reply arrives after a commit.

@answer scope="Presenter-led demo · Docker Compose · workshop slides 2–13"
@meta locale=en style=product repo_url=https://github.com/jilopezv/microservices-workshop repo_revision=5ef3ab6ce9a742e4140f8271477701ceb51748f3
@source gate title="Frontend routes for Monolith, Orders and Inventory" path=frontend/nginx.conf lines=27:45
@source modes title="Checkout modes and mode-specific API routes" path=frontend/app.js lines=13:30
@source direct title="Monolith wires checkout to a direct reservation call" path=monolith/app.py lines=15:24
@source coreorder title="Shared checkout and pending order status" path=workshop_core/orders.py lines=36:64
@source corestock title="Shared inventory commits and replays reservation decisions" path=workshop_core/inventory.py lines=38:55
@source compose title="Compose services and persistent data" path=compose.yaml lines=3:62
@source adapter title="Orders HTTP adapter and timeout handling" path=microservices/orders/checkpoint_client.py lines=8:23
@source version title="Inventory release message and health response" path=microservices/inventory/app.py lines=18:35
@source verify title="GitHub Actions runs smoke and contract checks" url=https://github.com/jilopezv/microservices-workshop/blob/5ef3ab6ce9a742e4140f8271477701ceb51748f3/.github/workflows/release-inventory.yml#L20-L37
@source publish title="Inventory image tagged with the source commit SHA" url=https://github.com/jilopezv/microservices-workshop/blob/5ef3ab6ce9a742e4140f8271477701ceb51748f3/.github/workflows/release-inventory.yml#L64-L73
@source delay title="Inventory delays the response after commit" path=microservices/inventory/app.py lines=53:66
@source deadline title="Orders reservation deadline" path=workshop_core/common.py lines=15:20
@source refresh title="Browser refreshes CAP stock and release metadata" path=frontend/app.js lines=37:58
@source retry title="Retry resends the saved order with the delay off" path=frontend/app.js lines=204:212
@source contract title="Four reservation contract checks use the CONTRACT SKU" path=inventory-lab/lab.py lines=57:80
@source patterns title="Standalone Saga compensation and CQRS projection" path=inventory-lab/patterns_demo.py lines=109:139

## Before sharing {#preflight}

Start Docker and run this from the project root. Use a new Compose project name for each fresh rehearsal and a free port. Keep this terminal open for the release and log commands.

```bash title="Start both checkout modes"
export COMPOSE_PROJECT_NAME=workshop-rehearsal WORKSHOP_PORT=8082
docker compose up --build --wait
```

Open the [checkout page](http://127.0.0.1:8082/). Check that both modes show **10 CAP units**, then leave **Checkout mode** set to **Monolith** before sharing. If reusing a project, click **Reset demo data** and confirm separately in each mode.

Open your deck, editor, terminal, GitHub Actions and Docker Hub. Keep a known-good v2 image tag ready as a fallback. If v2 is already published, start with a running Inventory container that shows v1.

## Show the monolith in the browser · Slide 2 {#monolith}

@architecture id=monolith-map title="Browser checkout with one Python backend process"
| mono-web | Checkout browser | external | source:modes |
| mono-gateway | NGINX frontend | frontend | source:gate |
| mono-app | Monolith app | backend | source:direct |
| mono-data | Monolith SQLite files | database | source:compose |
| mono-web > mono-gateway | Monolith mode |
| mono-gateway > mono-app | POST /checkout | emphasis |
| mono-app > mono-data | Order and stock |

**Do.** In **Monolith** mode, enter **order-01** and quantity **2**. Click **Place order**.

**Show.** Point to **Confirmed**, **HTTP 200** and CAP stock going **10 → 8**. In `monolith/app.py`, open `create_checkout()` and show the call to `inventory.reserve()`.[](source:direct)

**Say.** “Checkout already works. Orders and Inventory have separate responsibilities and run in one Python process, so both ship together.”

## Run the same checkout over HTTP · Slide 7 {#extraction}

@architecture id=service-map title="Browser checkout with Inventory extracted"
| browser | Checkout browser | external | source:modes |
| gateway | NGINX frontend | frontend | source:gate |
| orders | Orders service | backend | source:adapter |
| inventory | Inventory service | backend | source:delay |
| orders-data | Orders SQLite | database | source:coreorder |
| inventory-data | Inventory SQLite | database | source:corestock |
| browser > gateway | Microservices mode |
| gateway > orders | POST /checkout | emphasis |
| orders > inventory | POST /reservations | emphasis |
| gateway > inventory | Stock and release |
| orders > orders-data | Order status |
| inventory > inventory-data | Stock and decisions |

**Do.** Switch **Checkout mode** to **Microservices**. Wait for its separate CAP stock to show **10**. Place **order-01** for **2** with **Simulate a timeout after reservation** unchecked.

**Show.** The browser again shows **Confirmed**, **HTTP 200** and stock **10 → 8**. Point to the service entry points and the HTTP adapter.

| Open in the editor | What it does |
| --- | --- |
| `microservices/orders/app.py` | Serves the Orders API and updates checkout status. |
| `microservices/orders/checkpoint_client.py` | Calls `POST /reservations` with a deadline. |
| `microservices/inventory/app.py` | Serves the Inventory API and exposes its release label. |
| `workshop_core/orders.py` and `workshop_core/inventory.py` | Implement checkout and stock rules reused in both modes. |

**Say.** “The customer gets the same result because Orders asks Inventory for the same reservation over HTTP.”[](source:adapter)[](source:coreorder)[](source:corestock)

Ask the audience what happens when Inventory needs weekly changes and Orders ships monthly.

## Replace only Inventory · Slide 8 {#release}

@workflow id=release-flow title="Source commit to Inventory-only replacement"
| role external | Presenter action |
| role backend | Verification step |
| role cloud | Published image |
| release-edit | Push Inventory v2 | external | source:version |
| release-verify | Run release checks | backend | source:verify |
| release-image | Publish image by SHA | cloud | source:publish |
| release-pull | Replace Inventory only | external | source:compose |
| release-proof | Compare Orders IDs | backend |
| release-edit > release-verify | |
| release-verify > release-image | |
| release-image > release-pull | |
| release-pull > release-proof | |

**Do.** Show the current Inventory release and stock **8**. Record the Orders container ID before replacing anything.

```bash title="Record the running Orders container"
ORDERS_BEFORE="$(docker compose ps -q orders)"
printf '%s\n' "$ORDERS_BEFORE"
```

For a live publish, check out `main` and change `DEMO_RELEASE_NOTE` in `microservices/inventory/app.py` from **Workshop v1** to **Workshop v2**. Save the file and run:

```bash title="Commit and push the Inventory release"
git commit -m "Update Inventory workshop release message" -- microservices/inventory/app.py
git push origin main
git rev-parse HEAD
```

**Show.** Open the successful **publish** job in GitHub Actions. Find the same full commit SHA as an Inventory image tag on Docker Hub. With a prepared release, show its successful run and use its SHA in the next command.

```bash title="Pull and replace only Inventory"
HUB_USER="your-dockerhub-namespace"
NEW_SHA="full-commit-sha-from-the-successful-publish-job"

docker compose -f compose.yaml -f - up \
  --no-deps --no-build --pull always --wait inventory <<EOF
services:
  inventory:
    image: ${HUB_USER}/workshop-inventory:${NEW_SHA}
EOF

ORDERS_AFTER="$(docker compose ps -q orders)"
printf 'Orders before: %s\nOrders after:  %s\n' "$ORDERS_BEFORE" "$ORDERS_AFTER"
```

**Show.** Point to the matching Orders IDs. Click **Refresh inventory** and show **Workshop v2**, the new SHA and CAP stock still at **8**.

Place **release-01** for **1** to show **Confirmed** and stock **7**.

**Say.** “I pulled the image published by GitHub Actions and replaced only Inventory. Orders kept running and the Inventory volume preserved stock.”

If the publish is still running, pull the prepared v2 image. If neither image is ready, continue on the healthy version and place **release-01** so the timeout demo starts at **7**. Inventory replacement can briefly affect checkout requests.

## Show the timeout after commit · Slide 9 {#timeout}

@sequence id=recovery-sequence title="The first attempt and retry for order-02"
| actor web | Checkout browser | frontend | source:modes |
| actor order-service | Orders | backend | source:adapter |
| actor inv-service | Inventory | backend | source:delay |
| actor stock-db | Inventory SQLite | database | source:corestock |
| phase | First attempt · CAP 7 → 5 |
| web | order-service | Checkout with simulated delay | emphasis |
| order-service | inv-service | POST /reservations |
| inv-service | stock-db | Commit reservation |
| stock-db | inv-service | Commit complete | return |
| order-service | web | Deadline reached · 504 Pending | return |
| phase | Retry same order · CAP stays 5 |
| web | order-service | Retry same payload | emphasis |
| order-service | inv-service | POST /reservations |
| inv-service | stock-db | Read saved decision |
| stock-db | inv-service | Reserved | return |
| inv-service | order-service | 200 · stored decision | return |
| order-service | web | 200 Confirmed | return |

**Do.** In **Microservices** mode, place **order-02** for **2** with **Simulate a timeout after reservation** checked.

**Show.** Point to **Pending**, **HTTP 504** and CAP stock **7 → 5**. Inventory is running and serving stock reads. Orders gives up after **0.5 s** while Inventory delays the reply **1.5 s** after committing.[](source:deadline)[](source:delay)[](source:refresh)

```bash title="Find the two events for the order"
docker compose logs inventory orders | grep order-02
```

Point to `reservation_committed` and `inventory_call_timed_out` with the same trace ID.[](source:adapter)[](source:delay)

**Say.** “Orders stopped waiting for the reply. The trace shows that Inventory had already committed the reservation.”

## Retry the same order · Slide 10 {#recovery}

**Do.** Click **Retry same order**. The page sends the same **order-02**, CAP and quantity **2**, with the simulated delay off.[](source:retry)

**Show.** The result changes to **Confirmed**, **HTTP 200**. CAP stock stays at **5**.

**Say.** “Inventory recognizes this order ID and payload and returns the decision it saved. Orders can now confirm the checkout without taking two more units.”[](source:corestock)[](source:coreorder)

```bash title="Run the reservation contract checks"
docker compose exec -T orders python3 inventory-lab/lab.py \
  --inventory-url http://inventory:8766 contract
```

Show four passes covering reservation, replay, insufficient stock and conflicting reuse of an order ID. The command uses the **CONTRACT** SKU, so CAP stays at **5**.[](source:contract)

## Close the demo · Slides 12–13 {#decision}

For the optional patterns demo, run this from the project root:

```bash title="Show Saga and CQRS with fresh data"
python3 inventory-lab/patterns_demo.py
```

**Show Saga.** The reservation takes CAP stock from **10 to 8**. A simulated payment decline triggers compensation, restoring stock to **10**.[](source:patterns)

**Show CQRS.** The write model says **canceled**. The status query says **pending** until it applies the cancellation event, then reads **canceled**.[](source:patterns)

**Say.** “A circuit breaker could stop sending new requests when Inventory keeps failing. We would still need a way to learn what happened to orders that already timed out.”

Ask the audience what release constraint would justify the additional recovery work and who would own a pending checkout.

## Rehearsal checks {#checklist}

- [ ] Start with 10 CAP units in each mode and select Monolith before sharing.
- [ ] Confirm order-01 for two units in each mode. Each mode ends at 8.
- [ ] Verify that only Inventory changes and that release-01 takes stock to 7.
- [ ] Show order-02 pending with HTTP 504 and the shared trace ID.
- [ ] Retry order-02. Show HTTP 200 and CAP stock still at 5.
