# Inventory extraction rehearsal {#inventory-rehearsal}

Extracting Inventory lets it ship while Orders keeps running. Checkout still waits for Inventory over HTTP, so a lost reply can leave an order pending after stock has changed.

- The same two-unit checkout moves CAP stock from 10 to 8 in both designs.
- Orders owns order status. Inventory owns stock and reservation decisions.
- Retrying with the same order ID and payload confirms a pending checkout without taking stock twice.

@answer scope="Presenter rehearsal · fresh Docker Compose data"
@meta locale=en style=product repo_url=https://github.com/jilopezv/microservices-workshop.git repo_revision=ee5ddfcd3ef9cffe0df90c041a5d37ff90d8ae31
@source baseline title="Baseline command and temporary data" path=inventory-lab/lab.py lines=18:28
@source direct title="Monolith reservation adapter" path=inventory-lab/orders.py lines=55:66
@source orderdb title="Orders writes pending and final status" path=inventory-lab/orders.py lines=24:52
@source invdb title="Inventory commits and replays reservation decisions" path=inventory-lab/inventory.py lines=33:50
@source containers title="Service wiring and SQLite volumes" path=compose.yaml lines=3:41
@source gateway title="NGINX checkout and inventory routes" path=frontend/nginx.conf lines=22:30
@source http title="HTTP reservation adapter and timeout handling" path=inventory-lab/checkpoint_client.py lines=8:23
@source stockui title="Browser stock and release refresh" path=frontend/app.js lines=13:27
@source browserpost title="Browser checkout and Pending handling" path=frontend/app.js lines=61:84
@source browserretry title="Retry sends the saved payload without the delay flag" path=frontend/app.js lines=114:121
@source deadline title="Orders reservation deadline" path=inventory-lab/common.py lines=15:20
@source traceparent title="Trace identity and parent span propagation" path=inventory-lab/common.py lines=30:47
@source delay title="Inventory delays the reply after committing" path=inventory-lab/inventory.py lines=72:86
@source checks title="Reservation contract checks" path=inventory-lab/lab.py lines=56:79
@source verify title="Actions triggers, verification and publish gate" path=.github/workflows/release-inventory.yml lines=3:46
@source publish title="Inventory image build and commit SHA tag" path=.github/workflows/release-inventory.yml lines=49:76
@source gitops title="Actions records image digests on deploy-minikube" path=.github/workflows/release-inventory.yml lines=94:123
@source argocd title="Optional Argo CD application watches deploy-minikube" path=deploy/argocd-application.yaml lines=8:19

## 1. Checkout in one Python process {#monolith}

@architecture id=monolith-map title="Modular monolith · one process"
| baseline-cli | Baseline CLI | external | source:baseline |
| monolith-orders | Orders module | backend | source:direct |
| monolith-inventory | Inventory module | backend | source:invdb |
| monolith-order-db | Orders SQLite | database | source:orderdb |
| monolith-stock-db | Inventory SQLite | database | source:invdb |
| baseline-cli > monolith-orders | checkout |
| monolith-orders > monolith-inventory | direct Python call | emphasis |
| monolith-orders > monolith-order-db | order status |
| monolith-inventory > monolith-stock-db | reserve stock |

@steps id=monolith-steps
| cli-step | Baseline CLI | Run `python3 lab.py baseline` in `inventory-lab`. The two SQLite files live in temporary data. | monolith-map | baseline-cli |
| direct-step | Orders module | `baseline()` wires Orders to `Inventory.reserve()` through a local function call. Both modules ship together. | monolith-map | monolith-orders |
| baseline-result | Inventory SQLite | The baseline confirms the checkout for two CAP units. Stock goes from 10 to 8. | monolith-map | monolith-stock-db |

## 2. The same checkout over HTTP {#extraction}

@architecture id=service-map title="Extracted Inventory · three Compose services"
| browser | Checkout browser | external | source:browserpost |
| gateway | NGINX frontend | frontend | source:gateway |
| orders | Orders service | backend | source:http |
| inventory | Inventory service | backend | source:delay |
| orders-data | Orders SQLite | database | source:orderdb |
| inventory-data | Inventory SQLite | database | source:invdb |
| browser > gateway | same-origin HTTP |
| gateway > orders | POST /checkout | emphasis |
| orders > inventory | POST /reservations | emphasis |
| gateway > inventory | GET stock / health |
| orders > orders-data | order status |
| inventory > inventory-data | stock and decisions |

@steps id=extraction-steps
| reason-step | Inventory service | Suppose Inventory needs weekly releases and Orders has a monthly release window. The process split gives Inventory its own deployable unit. | service-map | inventory |
| adapter-step | Orders service | Put HTTP behind the Orders reservation adapter. Inventory still writes stock. The contract carries the order ID, SKU and quantity. | service-map | orders |
| happy-step | Checkout browser | From fresh stock, place `order-01` for two CAP units with the timeout off. The browser shows Confirmed, HTTP 200 and stock 8. | service-map | browser |
| refresh-step | NGINX frontend | After checkout or a refresh click, the browser reads stock and release metadata through separate Inventory GETs. | service-map | gateway |

## 3. Publish and replace Inventory on its own {#release}

@workflow id=release-flow title="Inventory release · GitHub Actions to local Compose"
| role external | Presenter action |
| role backend | Verification or deployment step |
| role cloud | Published image |
| release-edit | Push v2 to main | external |
| release-verify | Smoke and contract checks | backend | source:verify |
| release-image | Docker Hub image | cloud | source:publish |
| release-pull | Replace Inventory only | external | source:containers |
| release-proof | Compare Orders IDs | backend |
| release-order | Confirm release-01 | external | source:browserpost |
| release-edit > release-verify | |
| release-verify > release-image | verifies and publishes |
| release-image > release-pull | pull by SHA |
| release-pull > release-proof | |
| release-proof > release-order | |

@steps id=release-steps
| push-step | Push v2 to main | Record the Orders container ID. Change `DEMO_RELEASE_NOTE` from Workshop v1 to Workshop v2 and push the commit. | release-flow | release-edit |
| publish-step | Docker Hub image | On main, with verification passed and `DOCKERHUB_USERNAME` set, Actions publishes Inventory tagged with the source commit SHA. | release-flow | release-image |
| pull-step | Replace Inventory only | Use that SHA in the Compose image override and pull with `--no-deps --no-build --pull always --wait`. The Inventory volume carries stock across the replacement. | release-flow | release-pull |
| proof-step | Compare Orders IDs | Match the Orders IDs and refresh Inventory. Show Workshop v2 and stock still at 8, then confirm `release-01` for one unit. Stock reaches 7. | release-flow | release-proof |

If publishing runs long, use the prepared image or continue on the healthy version. Replace only Inventory. Checkout can briefly fail while Inventory restarts.

The first release or a manual publish-all run can also publish Orders and the frontend. Optional GitOps consumes image digests from `deploy-minikube` through Argo CD.[](source:publish)[](source:gitops)[](source:argocd)

## 4. Inventory commits, Orders times out, and retry confirms {#recovery}

@sequence id=recovery-sequence title="order-02 · the same reservation across two attempts"
| actor web | Checkout browser | frontend | source:browserretry |
| actor nginx | NGINX | frontend | source:gateway |
| actor order-service | Orders | backend | source:http |
| actor inv-service | Inventory | backend | source:delay |
| actor stock-db | Inventory SQLite | database | source:invdb |
| phase | First attempt · stock 7 → 5 |
| web | nginx | POST checkout · delay on | emphasis |
| nginx | order-service | POST /checkout |
| order-service | inv-service | POST /reservations + traceparent | emphasis |
| inv-service | stock-db | Commit reservation · CAP 7 → 5 |
| stock-db | inv-service | Commit complete | return |
| order-service | nginx | After 0.5 s · 504 Pending | return |
| nginx | web | 504 Pending | return |
| phase | Retry same order · stock stays 5 |
| web | nginx | POST same payload · delay off | emphasis |
| nginx | order-service | POST /checkout |
| order-service | inv-service | POST /reservations |
| inv-service | stock-db | Read saved decision |
| stock-db | inv-service | Reserved | return |
| inv-service | order-service | 200 · reserved decision | return |
| order-service | nginx | Save status · 200 Confirmed | return |
| nginx | web | 200 Confirmed | return |

@steps id=recovery-steps
| pending-step | Orders | Write Pending before calling Inventory. The adapter stops waiting at 0.5 seconds and returns HTTP 504. Orders keeps Pending. | recovery-sequence | order-service |
| commit-step | Inventory | Commit the two-unit reservation before delaying the reply by 1.5 seconds. The trace ID ties `reservation_committed` to `inventory_call_timed_out`. | recovery-sequence | inv-service |
| retry-step | Checkout browser | Click Retry same order. The browser resends `order-02`, CAP and quantity two without the delay flag. The retry creates a new trace ID. | recovery-sequence | web |
| replay-step | Inventory SQLite | Inventory reads the decision saved under the same order ID and payload. Orders confirms the checkout and stock stays at 5. | recovery-sequence | stock-db |

The 0.5 s deadline and 1.5 s delay are configured demo values. The checkout UI refreshes stock through the separate Inventory GET path.[](source:deadline)[](source:delay)[](source:stockui)[](source:traceparent)

## 5. What the contract checks prove {#contract}

| Case | Expected response | Inventory effect |
| --- | --- | --- |
| New order with enough stock | HTTP 200, `reserved` | Decrement stock and save the decision |
| Same order ID and payload | HTTP 200, stored decision | Preserve stock |
| New order with insufficient stock | HTTP 200, `declined` | Save the decline and preserve stock |
| Same ID with a different SKU or quantity | HTTP 409, `order_id_conflict` | Preserve stock and the original decision |

The four checks use the separate CONTRACT SKU so the CAP demo keeps its final count.[](source:checks)[](source:invdb)

## 6. When is the split worth it? {#decision}

| Design | What the audience should consider |
| --- | --- |
| Modular monolith | One release works when both teams can ship together. The local call stays in one process. |
| Synchronous HTTP in this demo | Inventory can ship alone. Checkout still waits and must recover when a reservation result is uncertain. |
| Message-based checkout | A proposal could return Pending immediately and confirm later when a reservation result arrives. |
| Saga compensation | A proposal could release the reservation if a later payment fails. |
| CQRS read model | A proposal could serve order status from a separate read model that may briefly lag. |

What release constraint would justify the recovery work on your project, and who would own a pending order?
