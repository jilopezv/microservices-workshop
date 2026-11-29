# Inventory reservation workshop

Run the checkout demo from your computer. It uses two small Python services, a JavaScript checkout screen, and separate SQLite databases for Orders and Inventory.

## Run locally

From this folder, with Docker running:

```sh
docker compose up --build --wait
```

Open [the checkout screen](http://127.0.0.1:8080). Each service keeps its data in a separate Docker volume. `docker compose down` stops the demo and keeps that data. To rehearse with a fresh stock count while keeping an earlier run, use a new Compose project name and port.

```sh
export COMPOSE_PROJECT_NAME=workshop-rehearsal WORKSHOP_PORT=8082
docker compose up --build --wait
```

## Presenter rehearsal

**Before sharing.** Work from the project root and choose either Docker Compose or the [GitOps setup](#connect-the-release-workflow). Keep the terminal, editor, and checkout browser ready. Start the browser demo with 10 CAP units and save the first browser order for the live session. If you use GitOps, sign in to GitHub Actions, Docker Hub, and Argo CD before sharing. Keep a copy of the expected rollout and trace output from your rehearsal.

### 00:04–00:09 · Show the monolith working

Run the terminal baseline.

```sh
(cd inventory-lab && python3 lab.py baseline)
```

**Show** `One process`, a confirmed checkout, and CAP stock going from **10 to 8**. Open [`baseline()`](inventory-lab/orders.py#L55) and point to the direct call to `Inventory.reserve()`. The baseline uses temporary data, so the browser starts separately at 10.

**Say** “Checkout works in one Python process. Orders owns the order and Inventory owns the stock. Both modules ship as one application.”

### 00:09–00:32 · Explain why we consider extracting Inventory

**Show** the release scenario, the boundary comparison, and the Codex plan. Use the hypothetical requirement that Inventory needs weekly releases and Orders has a monthly release window. Point out how the extracted version puts HTTP behind the Orders reservation adapter and keeps the stock write in Inventory.

**Say** “Suppose Inventory has a compatible change ready next Tuesday. With one deployable application, that change ships in a new build of the whole application. Let’s see whether the split lets us release Inventory while the existing Orders instance keeps running.”

### 00:32–00:38 · Repeat the same checkout after extraction

**Show** the browser at CAP stock **10**. Place `order-01` for **2** with **Simulate a timeout after reservation** off. Point to **Confirmed**, HTTP 200, and stock at **8**. In [`checkpoint_client.py`](inventory-lab/checkpoint_client.py), point to the `POST /reservations` call.

**Say** “The customer gets the same result. The reservation now crosses a network boundary.”

### 00:38–00:47 · Release Inventory on its own

**Show** stock at **8** and the current release. Record the Orders pod or container before editing `DEMO_RELEASE_NOTE` in [`inventory.py`](inventory-lab/inventory.py) from `Workshop v1` to `Workshop v2`. The message makes the new version visible.

**With GitOps**, run the release commands on `main`.

```sh
kubectl --context inventory-workshop -n workshop get pods -l app=orders
git add inventory-lab/inventory.py
git commit -m "Update Inventory workshop release message"
git push origin main
git rev-parse HEAD
```

Show the GitHub Actions run, the matching Docker Hub tag, and the new Argo CD revision. When that revision is **Synced** and **Healthy**, run:

```sh
kubectl --context inventory-workshop -n workshop rollout status deploy/inventory --timeout=90s
kubectl --context inventory-workshop -n workshop get pods -l app=orders
curl -fsS http://127.0.0.1:8080/api/inventory/health
```

**With Docker Compose**, run this sequence in the same project as the browser demo.

```sh
docker compose ps -q orders
RELEASE_SHA=rehearsal-v2 docker compose up --build --wait --no-deps inventory
docker compose ps -q orders
```

**Show** the same Orders instance, the new Inventory version after **Refresh inventory**, and stock still at **8**. Place **1** unit for `release-01`. Show another confirmation and stock at **7**.

**Say** “Inventory shipped on its own. Orders kept running and a new checkout succeeded. Checkout still depends on Inventory, so replacing it can briefly affect requests.”

If the rollout runs long, show the deployment evidence you have and continue on a healthy revision. Complete `release-01` there so the timeout example still starts at stock 7.

### 00:47–00:55 · Show what a network timeout adds

Ask what a timeout tells Orders about whether stock changed. Place `order-02` for **2** with **Simulate a timeout after reservation** on. **Show** HTTP **504**, **Pending**, and stock at **5**. Compare `reservation_committed` with `inventory_call_timed_out` and point out their shared trace ID.

For Docker Compose:

```sh
docker compose logs inventory orders | grep order-02
```

For Minikube:

```sh
kubectl --context inventory-workshop -n workshop logs deploy/inventory | grep order-02
kubectl --context inventory-workshop -n workshop logs deploy/orders | grep order-02
```

**Say** “Orders stopped waiting for a reply. The trace shows Inventory had already committed the reservation. We need the original order ID to recover safely.”

### 00:55–01:01 · Retry safely and verify the contract

Click **Retry same order**. **Show** `order-02` confirmed with HTTP **200** and stock still at **5**. Run the contract checks in the active environment.

For Docker Compose:

```sh
docker compose exec -T orders python3 lab.py --inventory-url http://inventory:8766 contract
```

For Minikube:

```sh
kubectl --context inventory-workshop -n workshop exec deploy/orders -- \
  python3 lab.py --inventory-url http://inventory:8766 contract
```

**Say** “Inventory returns the stored reservation decision for the same order ID and payload. The retry confirms the order without reserving another two units.”

At **01:01**, return to the slides for design options and the architecture decision. End with **“What release constraint would justify the extra recovery work on your project?”** Reserve **01:22–01:30** for Q&A.

The [original Python lab](inventory-lab/README.md) also runs in three terminals with Python 3.10 or later and no Docker.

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

3. **Start Minikube and install Argo CD.** Argo CD 3.4.14 is pinned to match Kubernetes 1.32, the default for the installed Minikube version. Use a fresh workshop profile. [Argo CD tested Kubernetes versions](https://argo-cd.readthedocs.io/en/release-3.4/operator-manual/installation/#tested-versions)

   ```sh
   minikube start -p inventory-workshop --driver=docker
   kubectl --context inventory-workshop create namespace argocd
   kubectl --context inventory-workshop -n argocd apply --server-side \
     -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.4.14/manifests/install.yaml
   kubectl --context inventory-workshop -n argocd rollout status deployment/argocd-server --timeout=180s
   ```

4. **Connect Argo CD to Git.** Replace `OWNER/REPO` in [the Application manifest](deploy/argocd-application.yaml). For a private GitHub repository, add read access in Argo CD. For private Docker Hub images, create the `workshop` namespace and configure a registry pull secret on its default service account before applying the manifest. The manifests use Minikube’s default storage class and cluster DNS suffix.

   ```sh
   kubectl --context inventory-workshop apply -f deploy/argocd-application.yaml
   kubectl --context inventory-workshop -n argocd get application inventory-workshop
   ```

5. **Open the frontend and Argo CD.** Once the application shows **Synced** and **Healthy**, run these in separate terminals. Use [checkout](http://127.0.0.1:8080) and [Argo CD](https://127.0.0.1:8081).

   ```sh
   kubectl --context inventory-workshop -n workshop port-forward svc/frontend 8080:80
   kubectl --context inventory-workshop -n argocd port-forward svc/argocd-server 8081:443
   ```

Use the [presenter rehearsal](#presenter-rehearsal) for the push and the live demo. A rollback is a revert of the image update on `deploy-minikube`.
