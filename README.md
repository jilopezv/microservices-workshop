# Inventory reservation workshop

Run the same checkout demo against two Python backends. The modular monolith runs Orders and Inventory in one process. The microservices backend runs them separately and sends reservations over HTTP.

- [Monolith](monolith/) contains the app, the direct reservation call, and its Dockerfile.
- [Orders](microservices/orders/) contains the Orders HTTP service, the reservation adapter, and its Dockerfile.
- [Inventory](microservices/inventory/) contains the Inventory HTTP service and its Dockerfile.
- [Frontend](frontend/) contains the checkout screen, NGINX configuration, Dockerfile, and Playwright project.
- [Workshop core](workshop_core/) contains the Python modules for checkout and stock updates used in both backends.

Compose builds the Python images from the repository root so their Dockerfiles can copy `workshop_core/`. The frontend builds from `frontend/` and serves static files through NGINX.

## Run locally

From this folder, with Docker running:

```sh
docker compose up --build --wait
```

Open [the checkout screen](http://127.0.0.1:8080) and choose **Microservices** or **Monolith** in **Checkout mode**. Switching reloads stock and release details from the selected backend. Each mode has its own orders and stock, so you can place the same order ID in both modes. The timeout checkbox is available in Microservices. If an order is pending, switch back to the mode that received it to retry.

To run just the monolith, use `docker compose up --build --wait frontend monolith` in a fresh Compose project. For just the microservices, use `docker compose up --build --wait frontend orders`. Compose starts Inventory as a dependency of Orders.

The monolith keeps its two SQLite files in one volume. The microservices each keep their own volume. `docker compose down` stops the demo and keeps the data. To rehearse with fresh stock while keeping an earlier run, use a new Compose project name and port.

```sh
export COMPOSE_PROJECT_NAME=workshop-rehearsal WORKSHOP_PORT=8082
docker compose up --build --wait
```

## Run from your IDE

Use Python 3.10 or later. Run the frontend and backend in separate configurations. For the monolith demo:

1. Run `monolith.app` as a Python module with the repository root as its working directory. Keep its default address and port, `127.0.0.1:8767`.
2. Open [`frontend/dev_server.py`](frontend/dev_server.py) and run it as a Python script. Open [the checkout screen](http://127.0.0.1:8080/) and select **Monolith**.

To enable **Reset demo data**, add `WORKSHOP_RESET_ENABLED=1` to the monolith run configuration's environment variables and restart the monolith. Its [health response](http://127.0.0.1:8767/health) should show `"reset_enabled": true`.

To open [Swagger UI](http://127.0.0.1:8080/docs/), install its local assets once with `npm --prefix frontend ci` from the repository root.

To use **Microservices** mode, run [Inventory](microservices/inventory/app.py) and [Orders](microservices/orders/app.py) as Python scripts in separate IDE configurations, each with the repository root as its working directory. Orders uses the working reservation adapter by default. The frontend connects to their default ports, `8766` and `8765`. Set `WORKSHOP_RESET_ENABLED=1` in both run configurations to enable reset. If port `8080` is in use, give the frontend script `--port 8082`.

## Reset demo data

Choose a **Checkout mode**, click **Reset demo data**, and confirm. This clears the selected mode's orders and reservations and restores CAP and CONTRACT stock to 10 units each. Select and reset the other mode separately if you want both fresh.

Through the gateway, send a JSON body of `{"confirm":true}` to `POST /api/monolith/reset` or `POST /api/orders/reset`. Orders calls Inventory's service endpoint at `POST /reset` and clears its own orders after Inventory confirms the reset. If that call fails with an uncertain outcome, retry the reset to resume checkout.

Local Compose enables reset by default. Set `WORKSHOP_RESET_ENABLED=0` before starting Compose to disable it. A standalone Python service must start with `WORKSHOP_RESET_ENABLED=1` to accept a reset. Both Orders and Inventory images need reset support for the microservices reset.

## API documentation

Open [Swagger UI](http://127.0.0.1:8080/docs/) or select **API docs** on the checkout screen. Use the definition selector to switch between the Monolith, Orders, and Inventory APIs. The page serves its assets locally.

| Backend | OpenAPI document | Operations |
| --- | --- | --- |
| Monolith | [JSON](http://127.0.0.1:8080/api/monolith/openapi.json) · [Source](monolith/openapi.json) | Checkout, stock, health, reset |
| Orders | [JSON](http://127.0.0.1:8080/api/orders/openapi.json) · [Source](microservices/orders/openapi.json) | Checkout, health, coordinated reset |
| Inventory | [JSON](http://127.0.0.1:8080/api/inventory/openapi.json) · [Source](microservices/inventory/openapi.json) | Reservations, stock, health, service reset |

Each Python app also serves its spec at `/openapi.json` when run directly. Swagger UI's **Try it out** sends real requests to the selected backend. The sample checkout and reservation requests use the separate CONTRACT SKU so they leave the CAP demo stock available.

## Browser test

The Playwright tests cover checkout in both modes, safe retries, and resetting each mode separately. Install the browser test dependencies in `frontend/` and run against a fresh Compose project.

```sh
(cd frontend && npm ci && npx playwright install chromium)
docker compose --project-name workshop-playwright down --volumes
COMPOSE_PROJECT_NAME=workshop-playwright WORKSHOP_PORT=8083 docker compose up --build --wait
WORKSHOP_URL=http://127.0.0.1:8083 npm --prefix frontend run test:e2e
docker compose --project-name workshop-playwright down
```

The spec defaults to `http://127.0.0.1:8080`; set `WORKSHOP_URL` to test a different frontend URL.

## Presenter rehearsal

**Before sharing.** Open the deck, checkout browser, editor, terminal, and the GitHub Actions and Docker Hub release pages. In one terminal, start a fresh Compose project for the presentation. Use a new project name if you have used this one for a rehearsal, and choose a free port.

```sh
export COMPOSE_PROJECT_NAME=workshop-live WORKSHOP_PORT=8082
docker compose up --build --wait
curl -fsS "http://127.0.0.1:${WORKSHOP_PORT}/api/inventory/stock/CAP"
```

Open [the live checkout](http://127.0.0.1:8082), confirm CAP stock at **10** in both modes, and save the first orders for the live demo. Keep this terminal open so the same Compose project and port are used for every step. Set `HUB_USER` to your Docker Hub namespace. Sign in before sharing if your images are private. Save the SHA of a known-good published Inventory image with a different release message. If you publish v2 before the session, start Compose from v1 first and leave it running. On slide 8, show the saved successful run and use its v2 SHA for the live pull.

### Slide 1 · 00:00–00:04 · When is a microservice worth extracting?

**Show** the cover. Tell attendees you’ll run everything on your computer and take questions along the way.

**Say** “We’ll prove that checkout works in one process, give Inventory a reason to release separately, and see what that costs when a reply times out.”

### Slide 2 · 00:04–00:09 · The working monolith

Run the baseline from the project root.

```sh
python3 inventory-lab/lab.py baseline
```

**Show** `One process`, a confirmed checkout, and CAP stock moving from **10 to 8**. Point to [`create_checkout()`](monolith/app.py#L15) and its direct call to `Inventory.reserve()`. This command uses temporary data. Switch the browser to **Monolith** and place `order-01` for **2** to show the same result with the persistent monolith backend.

**Say** “Checkout works. Orders and Inventory already have clear responsibilities, and both ship as one application.”

### Slide 3 · 00:09–00:15 · Why consider extracting Inventory?

**Show** the hypothetical release calendars. Inventory needs weekly changes and Orders has a monthly release window.

**Say** “Inventory has a compatible change ready next Tuesday. Can we ship it without replacing the Orders process?” Take one or two answers before showing the architecture comparison.

### Slide 4 · 00:15–00:21 · What changes at the boundary?

**Show** the two columns. Point to the direct call in the monolith and the HTTP call after extraction. Orders owns order status in both. Inventory owns stock and reservation decisions in both.

**Say** “We’ve moved the reservation call across a process boundary. Inventory still decides whether stock is available.”

### Slide 5 · 00:21–00:27 · The reservation contract

**Show** `POST /reservations`, the order ID, SKU and quantity, and the possible decisions. Point to **409** for a conflicting reuse of the same ID.

**Say** “For this checkout, the order ID is the idempotency key. Repeating the same ID and payload returns the stored reservation decision.” Ask which change would break the existing Orders version.

### Slide 6 · 00:27–00:32 · Planning the extraction with Codex

**Show** a prepared prompt or response. The plan should keep the stock write in Inventory, put HTTP behind the Orders adapter, and test a reply that arrives after a write has committed.

**Say** “We can change the call at the adapter and keep the reservation rule. What evidence would tell us whether Inventory committed before Orders timed out?”

### Slide 7 · 00:32–00:38 · Checkout over HTTP

**Show** the browser after switching to **Microservices**. Its CAP stock starts at **10**. Place `order-01` for **2** with the timeout checkbox off. Point to **Confirmed**, HTTP **200**, and stock **8**. In [`checkpoint_client.py`](microservices/orders/checkpoint_client.py), point to the reservation call and deadline.

**Say** “The customer gets the same result. This time Orders reaches Inventory over HTTP.”

### Slide 8 · 00:38–00:47 · An Inventory-only release

**Show** the current Inventory version and stock **8**. Record the Orders container ID first. In [Inventory's `app.py`](microservices/inventory/app.py), change `DEMO_RELEASE_NOTE` from `Workshop v1` to `Workshop v2`. With `main` checked out, commit just that file and push.

```sh
ORDERS_BEFORE="$(docker compose ps -q orders)"
printf '%s\n' "$ORDERS_BEFORE"
git commit -m "Update Inventory workshop release message" -- microservices/inventory/app.py
git push origin main
git rev-parse HEAD
```

Open the successful **publish** job in GitHub Actions and show the matching commit tag on Docker Hub. Set the Docker Hub namespace and full source commit SHA, then pull and replace only Inventory.

```sh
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

**Show** the matching Orders IDs and click **Refresh inventory**. Point to the new Inventory version and stock still at **8**. Place `release-01` for **1** and show another confirmed checkout and stock **7**.

**Say** “Actions built and published the image. I deployed it manually with Compose. Inventory changed while Orders kept running. Replacing Inventory can still briefly affect checkout requests.”

If the publish job runs long, show the build in progress and deploy the prepared image from your rehearsal. If neither image is ready, continue on the healthy version and complete `release-01` so the timeout still starts at 7.

### Slide 9 · 00:47–00:55 · The cost of a network timeout

Ask whether a timeout tells Orders if stock changed. Place `order-02` for **2** with **Simulate a timeout after reservation** on. **Show** HTTP **504**, **Pending**, and stock **5**.

```sh
docker compose logs inventory orders | grep order-02
```

**Show** `reservation_committed` and `inventory_call_timed_out` with the same trace ID.

**Say** “Orders stopped waiting for a reply. The trace tells us Inventory had already committed the reservation.”

### Slide 10 · 00:55–01:01 · A safe retry

Click **Retry same order**. **Show** `order-02` confirmed with HTTP **200** and stock still **5**. Run the four contract checks.

```sh
docker compose exec -T orders python3 inventory-lab/lab.py --inventory-url http://inventory:8766 contract
```

**Say** “Inventory recognizes the same order ID and payload and returns the stored decision. That confirms the checkout without taking another two units.”

### Slide 11 · 01:01–01:07 · HTTP calls and message-based workflows

**Show** the synchronous and asynchronous columns. Ask how long their customers would accept a pending order.

**Say** “Our checkout waits for Inventory over HTTP. A message-based checkout could return pending immediately and update the status when the reservation result arrives.”

### Slide 12 · 01:07–01:13 · Circuit breaker, Saga and CQRS

**First two minutes · Circuit breaker.** Return to the timeout on slide 9. Suppose Inventory calls keep timing out. A breaker on the Orders-to-Inventory call can open after a configured failure threshold. While open, new calls fail immediately without contacting Inventory. After a cooldown, a small number of probe calls test whether Inventory has recovered.

**Say** “The breaker protects the next call. For the reservation that already timed out, we still need the trace or a same-order retry to find out what committed.” Present this as a design option. The browser demo uses a timeout and an idempotent retry. [Circuit breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)

**Next three minutes · Saga and CQRS.** From the project root, run:

```sh
python3 inventory-lab/patterns_demo.py
```

**Show Saga.** CAP stock goes from **10 to 8** when Inventory commits the reservation. Simulated payment declines. Inventory commits a compensating release and stock returns to **10**.

**Show CQRS.** The Orders write model already says **canceled**. The separate read model still says **pending** until the cancellation event is applied. The status query then returns **canceled**.

**Last minute.** Ask which problem each pattern addresses. The circuit breaker avoids repeated calls to an unhealthy dependency. Saga compensates for work that already committed. CQRS gives status queries a separate model.

The [standalone example](inventory-lab/patterns_demo.py) runs on fresh temporary SQLite databases. It has its own stock for every rehearsal.

### Slide 13 · 01:13–01:22 · When is the split worth it?

**Show** the evidence from the demo. The same checkout worked in both designs. You could release Inventory separately, and the network timeout required tracing and safe recovery. Ask what kind of release constraint would make that work worthwhile.

**Ask Codex** to compare the monolith with the extracted Orders and Inventory code: what the split added in code, infrastructure and failure handling, and which planned failure scenarios the demo actually showed. Use a prepared response if a live reply takes more than a minute, and check it against the demo evidence.

**Say** “If Orders and Inventory can ship together, I’d keep this small app as a modular monolith. I’d split when separate releases solve a real problem the team can operate.”

### Slide 14 · 01:22–01:30 · Architecture decision and Q&A

**Show** the decision slide and reserve eight minutes for questions. If the room is quiet, ask for an example of a change that must ship separately from Orders and who would recover a pending checkout.

The session is a presenter-led demo. Close by pointing attendees to the [hands-on lab](inventory-lab/README.md), shown on slide 14. In about 40 minutes in pairs, they implement the Orders adapter in `microservices/orders/starter_client.py`, release Inventory on its own, and recover a timed-out order. It runs in three terminals with Python 3.10 or later and no Docker.

## Connect the release workflow

1. **Set up a GitHub repository and three Docker Hub repositories** named `workshop-inventory`, `workshop-orders`, and `workshop-frontend`. In the GitHub repository, set the Actions variable `DOCKERHUB_USERNAME` to the Docker Hub namespace and the Actions secret `DOCKERHUB_TOKEN` to a token that can push to those repositories. The workflow also needs permission to push to the repository’s `deploy-minikube` branch.
2. **Push this project to `main`.** To connect this folder to a new empty GitHub repository, replace `OWNER/REPO` and run these commands:

   ```sh
   git init -b main
   git add .
   git commit -m "Initialize inventory workshop"
   git remote add origin https://github.com/OWNER/REPO.git
   git push -u origin main
   ```

   [Release Inventory](.github/workflows/release-inventory.yml) runs the smoke and contract checks. The first successful release publishes all three multi-platform images and creates `deploy-minikube` with their image digests. Later pushes to `main` publish Inventory and update its digest. To publish Orders and the frontend again, run the workflow manually on `main` and select **Also release Orders and the frontend**.

## Optional Kubernetes reference

The Kubernetes manifests deploy the microservices backend. Use the Docker Compose rehearsal above for both checkout modes.

1. **Start Minikube and install Argo CD.** Argo CD 3.4.14 is pinned to match Kubernetes 1.32, the default for the installed Minikube version. Use a fresh workshop profile. [Argo CD tested Kubernetes versions](https://argo-cd.readthedocs.io/en/release-3.4/operator-manual/installation/#tested-versions)

   ```sh
   minikube start -p inventory-workshop --driver=docker
   kubectl --context inventory-workshop create namespace argocd
   kubectl --context inventory-workshop -n argocd apply --server-side \
     -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.4.14/manifests/install.yaml
   kubectl --context inventory-workshop -n argocd rollout status deployment/argocd-server --timeout=180s
   ```

2. **Connect Argo CD to Git.** Replace `OWNER/REPO` in [the Application manifest](deploy/argocd-application.yaml). For a private GitHub repository, add read access in Argo CD. For private Docker Hub images, create the `workshop` namespace and configure a registry pull secret on its default service account before applying the manifest. The manifests use Minikube’s default storage class and cluster DNS suffix.

   ```sh
   kubectl --context inventory-workshop apply -f deploy/argocd-application.yaml
   kubectl --context inventory-workshop -n argocd get application inventory-workshop
   ```

3. **Open the frontend and Argo CD.** Once the application shows **Synced** and **Healthy**, run these in separate terminals. Use [checkout](http://127.0.0.1:8080) and [Argo CD](https://127.0.0.1:8081).

   ```sh
   kubectl --context inventory-workshop -n workshop port-forward svc/frontend 8080:80
   kubectl --context inventory-workshop -n argocd port-forward svc/argocd-server 8081:443
   ```

Use the [presenter rehearsal](#presenter-rehearsal) for the push and the live demo. A rollback is a revert of the image update on `deploy-minikube`.
