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

The Inventory, Orders and monolith images enable reset by default, so containers started with Compose, `docker run` or the Kubernetes manifests accept it. Set `WORKSHOP_RESET_ENABLED=0` before starting Compose, or pass `-e WORKSHOP_RESET_ENABLED=0` to `docker run`, to disable it. A standalone Python service must start with `WORKSHOP_RESET_ENABLED=1` to accept a reset. Both Orders and Inventory images need reset support for the microservices reset.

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

**Before sharing.** Open the deck, checkout browser, editor, terminal, and a successful GitHub Actions run to show as the CI/CD example. In one terminal, start a fresh Compose project for the presentation. Use a new project name if you have used this one for a rehearsal, and choose a free port.

```sh
export COMPOSE_PROJECT_NAME=workshop-live WORKSHOP_PORT=8082
docker compose up --build --wait
curl -fsS "http://127.0.0.1:${WORKSHOP_PORT}/api/inventory/stock/CAP"
```

Open [the live checkout](http://127.0.0.1:8082), confirm CAP stock at **10** in both modes, and save the first orders for the live demo. Keep this terminal open so the same Compose project and port are used for every step. Check that [Inventory's `app.py`](microservices/inventory/app.py) says `Workshop v1` and the checkout page shows that release. Demo 3 rebuilds Inventory locally, so no Docker Hub image is needed.

### Slide 1 · 00:00–00:02 · From Monolith to Microservices

**Show** the cover. Tell attendees you’ll run everything on your computer and take questions along the way.

**Say** “We’ll prove that checkout works in one process, give Inventory a reason to release separately, and see what that costs when a reply times out.”

### Slide 2 · 00:02–00:04 · What you'll learn today

**Show** the four learning objectives and the five agenda blocks with their times. Tell attendees they can ask questions at any time and that open Q&A closes the session. Return to the objectives on the takeaways slide.

### Slide 3 · 00:04–00:07 · Key concepts · How software is shaped

**Show** the glossary table: monolith, modular monolith, microservice, API contract, sync vs async. Point to where each one appears in the demo.

**Say** “A microservice is defined by independence, not size. It owns its data and can be deployed and released on its own.”

### Slide 4 · 00:07–00:09 · Key concepts · Tools in the demo

**Show** Docker, Docker Compose, Docker Hub, GitHub Actions, NGINX and idempotency. Mention that timeout and trace ID come up in Demo 4.

### Slide 5 · 00:09–00:11 · Today's demo is one option among many

**Show** the five options. We build option 2 live: Inventory extracted and called over HTTP. The cards link to interactive [flow diagrams](https://jilopezv.github.io/microservices-workshop/docs/flows/) made with Archify:

| Option | Flow diagram |
| --- | --- |
| Modular monolith (start) | [01-monolith.html](docs/flows/01-monolith.html) |
| Extracted service (today) | [02-microservices.html](docs/flows/02-microservices.html) |
| Release pipeline (Demo 3) | [03-release-pipeline.html](docs/flows/03-release-pipeline.html) |
| API gateway | [04-api-gateway.html](docs/flows/04-api-gateway.html) |
| Façade / orchestrator | [05-facade-orchestrator.html](docs/flows/05-facade-orchestrator.html) |
| Event-driven | [06-event-driven.html](docs/flows/06-event-driven.html) |
| Kubernetes + GitOps (production slide) | [07-kubernetes-gitops.html](docs/flows/07-kubernetes-gitops.html) |
| Timeout after commit (Demo 4) | [08-timeout-after-commit.html](docs/flows/08-timeout-after-commit.html) |

**Say** “There is no single right shape. Pick the simplest one that solves a real problem you have.”

### Slide 6 · 00:11–00:15 · The working monolith

Run the baseline from the project root.

```sh
python3 inventory-lab/lab.py baseline
```

**Show** `One process`, a confirmed checkout, and CAP stock moving from **10 to 8**. Point to [`create_checkout()`](monolith/app.py#L15) and its direct call to `Inventory.reserve()`. This command uses temporary data. Switch the browser to **Monolith** and place `order-01` for **2** to show the same result with the persistent monolith backend.

**Say** “Checkout works. Orders and Inventory already have clear responsibilities, and both ship as one application.”

### Slide 7 · 00:15–00:18 · Why consider extracting Inventory?

**Show** the hypothetical release calendars. Inventory needs weekly changes and Orders has a monthly release window.

**Say** “Inventory has a compatible change ready next Tuesday. Can we ship it without replacing the Orders process?” Take one or two answers before showing the architecture comparison.

**Also point to** the four other reasons teams split a service out: independent scaling, failure isolation, team autonomy, and a technology per service. Today we only test independent release.

### Slide 8 · 00:18–00:21 · How do you decide what becomes a service?

**Show** the three heuristics: follow the business (bounded contexts such as Orders, Inventory and Payments, not technical layers), follow the teams (Conway's law: one team owns a service end to end), and follow change and data (what changes together and shares data stays together). Close with the quick test: can it be released, scaled and understood without the others?

**Ask** “If we added Payments, would it be part of Orders or its own service?”

References: [Martin Fowler · Bounded Context](https://martinfowler.com/bliki/BoundedContext.html) · [Martin Fowler · Conway's Law](https://martinfowler.com/bliki/ConwaysLaw.html)

### Slide 9 · 00:21–00:24 · How to migrate: the strangler fig pattern

**Show** the three steps: put a router in front, move one capability, repeat and retire. Our NGINX is the router, and the workshop deliberately stops at step 2. Contrast it with a big-bang rewrite, where nothing ships until everything works.

Reference: [Martin Fowler · Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html)

### Slide 10 · 00:24–00:28 · What changes at the boundary?

**Show** the two columns. Point to the direct call in the monolith and the HTTP call after extraction. Orders owns order status in both. Inventory owns stock and reservation decisions in both.

**Say** “We’ve moved the reservation call across a process boundary. Inventory still decides whether stock is available.”

**Data across services.** No service reads another service's database. To read the other side's data, call its API or keep a local copy updated by events. There is no transaction across two databases, so changes that touch both need idempotent retries (as in this demo), a Saga, or the outbox pattern: save the change and the outgoing event in one local transaction and publish the event afterwards.

### Slide 11 · 00:28–00:32 · The reservation contract

**Show** `POST /reservations`, the order ID, SKU and quantity, and the possible decisions. Point to **409** for a conflicting reuse of the same ID.

**Say** “For this checkout, the order ID is the idempotency key. Repeating the same ID and payload returns the stored reservation decision.” Ask which change would break the existing Orders version.

### Slide 12 · 00:32–00:36 · Checkout over HTTP

**Show** the browser after switching to **Microservices**. Its CAP stock starts at **10**. Place `order-01` for **2** with the timeout checkbox off. Point to **Confirmed**, HTTP **200**, and stock **8**. In [`checkpoint_client.py`](microservices/orders/checkpoint_client.py), point to the reservation call and deadline.

**Say** “The customer gets the same result. This time Orders reaches Inventory over HTTP.”

### Slide 13 · 00:36–00:43 · An Inventory-only release

**Show** the current Inventory release and stock **8**. Record the Orders container ID first, in the terminal that started Compose. In [Inventory's `app.py`](microservices/inventory/app.py), change `DEMO_RELEASE_NOTE` from `Workshop v1` to `Workshop v2`. Commit just that file (no push needed), then rebuild and replace only Inventory, labelled with the new commit.

```sh
ORDERS_BEFORE="$(docker compose ps -q orders)"
printf '%s\n' "$ORDERS_BEFORE"

git commit -m "Update Inventory workshop release message" -- microservices/inventory/app.py
RELEASE_SHA=$(git rev-parse --short HEAD) docker compose up --build --no-deps --wait inventory

ORDERS_AFTER="$(docker compose ps -q orders)"
printf 'Orders before: %s\nOrders after:  %s\n' "$ORDERS_BEFORE" "$ORDERS_AFTER"
```

You don't need to remove the old container or image: Compose replaces the container and the old image is just unused. Don't run `docker compose down`, which stops Orders too, and never `down -v`, which deletes the volumes and resets the stock. Without `RELEASE_SHA`, the page shows the release as `local` both before and after.

**Show** the matching Orders IDs and click **Refresh inventory**. Point to `Workshop v2`, the new short SHA, and stock still at **8**. Place `release-01` for **1** and show another confirmed checkout and stock **7**.

**Say** “I rebuilt and replaced only Inventory. Orders kept running, and the Inventory volume kept the stock. Replacing Inventory can still briefly affect checkout requests.”

**How a real team does it.** Open the [release pipeline diagram](docs/flows/03-release-pipeline.html) or a successful GitHub Actions run you prepared. In a team you only push: GitHub Actions runs the smoke and contract tests, then publishes the image to Docker Hub tagged with the commit SHA, and the deploy pulls that exact image instead of building it on a laptop.

If the build fails, continue on the healthy version and complete `release-01` so the timeout still starts at 7. After the session, undo the release with `git revert --no-edit HEAD` and rebuild Inventory the same way to rehearse again.

<details>
<summary>Optional: deploy the image published by GitHub Actions instead</summary>

Push the commit, wait for the **publish** job to pass, then pull and replace only Inventory:

```sh
git push origin main
HUB_USER="your-dockerhub-namespace"
NEW_SHA="$(git rev-parse HEAD)"

docker compose -f compose.yaml -f - up \
  --no-deps --no-build --pull always --wait inventory <<EOF
services:
  inventory:
    image: ${HUB_USER}/workshop-inventory:${NEW_SHA}
EOF
```

</details>

### Slide 14 · 00:43–00:48 · The cost of a network timeout

Ask whether a timeout tells Orders if stock changed. Place `order-02` for **2** with **Simulate a timeout after reservation** on. **Show** HTTP **504**, **Pending**, and stock **5**.

```sh
docker compose logs inventory orders | grep order-02
```

**Show** `reservation_committed` and `inventory_call_timed_out` with the same trace ID.

**Say** “Orders stopped waiting for a reply. The trace tells us Inventory had already committed the reservation.”

### Slide 15 · 00:48–00:52 · A safe retry

Click **Retry same order**. **Show** `order-02` confirmed with HTTP **200** and stock still **5**. Run the four contract checks.

```sh
docker compose exec -T orders python3 inventory-lab/lab.py --inventory-url http://inventory:8766 contract
```

**Say** “Inventory recognizes the same order ID and payload and returns the stored decision. That confirms the checkout without taking another two units.”

### Slide 16 · 00:52–00:55 · Waiting for an answer vs sending a message

**Show** the synchronous and asynchronous columns. Ask how long their customers would accept a pending order.

**Say** “Our checkout waits for Inventory over HTTP. A message-based checkout could return pending immediately and update the status when the reservation result arrives.”

### Slide 17 · 00:55–00:59 · How services talk: protocols and messaging

**Show** the five rows: REST over HTTP (what we use), gRPC, GraphQL, message queue or service bus, and event streaming. The first three make the caller wait; the last two don't. Clarify the words: a message broker is the server that stores and delivers messages, a service bus is usually a managed broker with extras such as topics and dead-letter queues, a queue delivers each message to one consumer and a topic to many.

**Ask** “If Inventory took 30 seconds to reserve stock, which row would you pick for the Orders-to-Inventory call?”

References: [Microsoft · Communication in a microservice architecture](https://learn.microsoft.com/en-us/dotnet/architecture/microservices/architect-microservice-container-applications/communication-in-microservice-architecture) · [Microsoft · Interservice communication](https://learn.microsoft.com/en-us/azure/architecture/microservices/design/interservice-communication) · [gRPC introduction](https://grpc.io/docs/what-is-grpc/introduction/)

### Slide 18 · 00:59–01:02 · Who coordinates the services? Gateway vs façade

**Show** the comparison. An API gateway is the front door that routes and applies shared rules such as auth and rate limits; our NGINX is a minimal one. A façade or orchestrator owns a business process and calls each service in order, undoing steps on failure. Open the [gateway](docs/flows/04-api-gateway.html) or [façade](docs/flows/05-facade-orchestrator.html) flow if there is time.

### Slide 19 · 01:02–01:05 · Circuit breaker, Saga and CQRS

**First two minutes · Circuit breaker.** Return to the timeout on slide 14. Suppose Inventory calls keep timing out. A breaker on the Orders-to-Inventory call can open after a configured failure threshold. While open, new calls fail immediately without contacting Inventory. After a cooldown, a small number of probe calls test whether Inventory has recovered.

**Say** “The breaker protects the next call. For the reservation that already timed out, we still need the trace or a same-order retry to find out what committed.” Present this as a design option. The browser demo uses a timeout and an idempotent retry. [Circuit breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)

**Next three minutes · Saga and CQRS.** From the project root, run:

```sh
python3 inventory-lab/patterns_demo.py
```

**Show Saga.** CAP stock goes from **10 to 8** when Inventory commits the reservation. Simulated payment declines. Inventory commits a compensating release and stock returns to **10**.

**Show CQRS.** The Orders write model already says **canceled**. The separate read model still says **pending** until the cancellation event is applied. The status query then returns **canceled**.

**Last minute.** Ask which problem each pattern addresses. The circuit breaker avoids repeated calls to an unhealthy dependency. Saga compensates for work that already committed. CQRS gives status queries a separate model.

The [standalone example](inventory-lab/patterns_demo.py) runs on fresh temporary SQLite databases. It has its own stock for every rehearsal.

### Slide 20 · 01:05–01:08 · When microservices go too far: the Death Star

**Show** the illustrative dependency graph. “Death Star” is the nickname for the call graph of a system with hundreds of microservices where everything calls everything. Walk through the symptoms (long synchronous call chains, services that can’t release alone, nobody can draw the whole system) and the ways out (domain boundaries, one entry point per domain, events instead of call chains, merging services back).

**Ask** “Our demo has two services. When would adding a third one stop paying off?”

References: [Uber · Domain-Oriented Microservice Architecture](https://www.uber.com/blog/microservice-architecture/) · [Segment · Goodbye Microservices](https://segment.com/blog/goodbye-microservices) · [Martin Fowler · Microservice Premium](https://martinfowler.com/bliki/MicroservicePremium.html) · [Martin Fowler · MonolithFirst](https://martinfowler.com/bliki/MonolithFirst.html)

### Slide 21 · 01:08–01:12 · Running microservices in production

**Show** the four areas a team must run once services leave the laptop: orchestration and scaling, health checks, observability (logs, metrics, traces, alerts) and security between services. Each box says what this repo has. Be clear that the workshop has health checks, trace IDs, Actions secrets and one public entry point, but no metrics, alerts or service-to-service authentication. The [Kubernetes + GitOps diagram](docs/flows/07-kubernetes-gitops.html) shows the optional Minikube and Argo CD setup.

### Slide 22 · 01:12–01:15 · You build it, you run it: ready for production?

**Show** the eight-item checklist and its "In the demo" / "Not in the demo" labels. Every item is needed for every service, which is the operations cost on the next slide.

**Ask** “Which missing item would hurt first if this checkout went live tomorrow?”

### Slide 23 · 01:15–01:20 · When is the split worth it?

**Show** the evidence from the demo. The same checkout worked in both designs. You could release Inventory separately, and the network timeout required tracing and safe recovery. Ask what kind of release constraint would make that work worthwhile.

**Ask Codex** to compare the monolith with the extracted Orders and Inventory code: what the split added in code, infrastructure and failure handling, and which planned failure scenarios the demo actually showed. Use a prepared response if a live reply takes more than a minute, and check it against the demo evidence.

**Say** “If Orders and Inventory can ship together, I’d keep this small app as a modular monolith. I’d split when separate releases solve a real problem the team can operate.”

### Slide 24 · 01:20–01:22 · Key takeaways

**Show** the five takeaways and tie each to something the room saw: the Inventory-only release, the working monolith, the timeout and safe retry, the boundary and migration slides, and the options spectrum. Ask which agenda objective still feels unclear and use it to open the Q&A.

### Slide 25 · 01:22–01:30 · Architecture decision and Q&A

**Show** the decision slide and reserve eight minutes for questions. If the room is quiet, ask for an example of a change that must ship separately from Orders and who would recover a pending checkout.

The session is a presenter-led demo. Close by pointing attendees to the [hands-on lab](inventory-lab/README.md), shown on slide 25. In about 40 minutes in pairs, they implement the Orders adapter in `microservices/orders/starter_client.py`, release Inventory on its own, and recover a timed-out order. It runs in three terminals with Python 3.10 or later and no Docker.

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
