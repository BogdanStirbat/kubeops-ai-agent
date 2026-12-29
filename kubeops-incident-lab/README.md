# KubeOps AI — Kubernetes incident laboratory

Local-first, intentionally failure-prone distributed application for building and evaluating a Kubernetes incident investigation agent. This is the incident lab, containing a sample distributed Spring Boot app and scripts for generating incidents in this sample app, in order to test the KubeOps AI Agent.

Technologies:
- Java 21
- Spring Boot 4.2.1
- Maven 
- kind
- PostgreSQL

## Architecture

```mermaid
flowchart TD
  L[Load generator: 8 concurrent clients] --> O[Order service]
  O --> I[Inventory service]
  O --> P[Payment service]
  O --> DB[(PostgreSQL)]
  I --> DB
  P --> DB
  O -. OTLP traces .-> J[Jaeger]
  I -. OTLP traces .-> J
  P -. OTLP traces .-> J
  M[Prometheus] -. scrapes .-> O
  M -. scrapes .-> I
  M -. scrapes .-> P
  M --> K[kube-state-metrics]
  M --> C[kubelet cAdvisor via API server]
```

All application pods are in `shop`, observability in `observability`, and a separate worker hosts only a pressure canary (and Kubernetes system DaemonSets). Application traffic uses ClusterIP Services. There is no public ingress. Application stdout logs are structured JSON and include trace/span correlation when a traced request is active. Spring's auto-configured RestClient builder propagates trace context. Custom spans cover inventory lookup and payment DB checkout. Jaeger is all-in-one with transient storage. Prometheus discovers pods even when not Ready, scrapes every five seconds, and evaluates basic alert rules. Logs are read through Kubernetes API, not a Loki installation.

The shop is intentionally simplified: inventory is a read-only stock check, payment is simulated, and accepted orders are written to PostgreSQL. There are no financial transactions, distributed transactions or exactly-once guarantees. All three applications share a database with separate tables to keep the environment small. PostgreSQL uses emptyDir; data survives container restart, not pod replacement. The load generator writes order records continuously; stop the lab when not in use.

## Prerequisites

- Linux, macOS or WSL2 with Bash and Docker running; recommended Docker resources: 6–8 CPUs, 10–12 GiB RAM, 20 GiB disk. A three-node cluster is intentional for the isolated pressure case.
- JDK 21, Maven 3.9+, kind 0.33.0 and kubectl 1.36.x (CI uses 1.36.8); Python 3.10+.
- Internet access for Maven dependencies and container images. Kubernetes 1.36.4 is pinned to the official kind 0.33.0 node image digest for reproducibility. Use a supported minor version and revisit the patch baseline regularly. Other image tags are local lab baselines, not all latest or digest-pinned.
- Optional static validation and node pressure: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`.

## Quick start

```bash
# From repository root
chmod +x scripts/*.sh incident-lab/*/*.sh
./scripts/up.sh                  # Maven verify, build 3 images, create kind, deploy, smoke
./scripts/telemetry-smoke.sh      # Confirm HTTP metrics and a cross-service trace
kubectl --context kind-kubeops -n shop get pods,svc
```

`up.sh` is intended for a fresh lab. It reuses the named cluster if present and refuses to deploy while an incident is active. If you rebuild images with the same tag, use `kubectl --context kind-kubeops -n shop rollout restart deployment/order-service deployment/inventory-service deployment/payment-service deployment/pressure-canary` after `up.sh`, or delete/recreate the disposable cluster. Do not run these scripts against existing infrastructure. Every kubectl operation explicitly targets `kind-kubeops`.

In separate terminals:

```bash
kubectl --context kind-kubeops -n shop port-forward svc/order-service 8080:8080
kubectl --context kind-kubeops -n observability port-forward svc/prometheus 9090:9090
kubectl --context kind-kubeops -n observability port-forward svc/jaeger 16686:16686
```

Then use `http://localhost:9090` (Prometheus), `http://localhost:16686` (Jaeger), and:

```bash
curl -i -X POST http://localhost:8080/orders \
  -H 'Content-Type: application/json' -d '{"sku":"SKU-1","quantity":1}'
curl http://localhost:8080/actuator/health
curl http://localhost:8080/actuator/prometheus
kubectl --context kind-kubeops -n shop logs deploy/order-service --tail=20
```

Expected healthy response: `201 Created` with an order ID and `ACCEPTED`. Inventory: `GET /inventory/SKU-1?quantity=1`. Payment: `POST /payments` with `{"orderId":"test","amountCents":1000}`. Every service exposes `/actuator/health`, `/actuator/health/liveness`, `/actuator/health/readiness`, `/actuator/prometheus`, `/actuator/metrics` and `/actuator/info`. The default probe checks deliberately do not include external dependencies; a dependency outage should not restart all services.

## Incident catalog

| ID | Scenario | Mechanism | Difficulty |
|---|---|---|---|
| INC-001 | crashloopbackoff | Empty required PAYMENT_URL | Easy |
| INC-002 | imagepullbackoff | Nonexistent image tag | Easy |
| INC-003 | pending-pod | Impossible node selector | Easy |
| INC-004 | oomkilled | Native memory allocation > container limit | Medium |
| INC-005 | readiness-probe-failure | Wrong readiness path | Medium |
| INC-006 | service-unavailable | Wrong inventory Service selector | Medium |
| INC-007 | failed-deployment | Invalid new configuration, old ReplicaSet retained | Medium |
| INC-008 | elevated-p99-latency | 1200 ms inventory delay | Hard |
| INC-009 | database-connection-exhaustion | Two JDBC connections, held four seconds | Hard |
| INC-010 | node-pressure | Real kubelet threshold misconfiguration on isolated worker | Hard / opt-in |

Each incident has a known-good resource, broken resource (or host config script for node pressure), executable inject/verify/restore wrappers and JSON oracle. Normal incidents deliberately use Recreate strategy so the old version cannot mask the fault; failed-deployment uses RollingUpdate with `maxUnavailable: 0` to exercise a stalled rollout. Injection refuses to overlap incidents. Verification polls actual evidence instead of assuming apply succeeded. Restore reapplies the baseline and smoke tests the order flow. It does not erase historical telemetry or failed ReplicaSets/events. Use time windows for every evaluation.

```bash
./scripts/lab.sh list
./incident-lab/crashloopbackoff/inject.sh
./incident-lab/crashloopbackoff/verify.sh
kubectl --context kind-kubeops -n shop get pods
kubectl --context kind-kubeops -n shop logs deploy/order-service --previous
# Investigate before restoring
./incident-lab/crashloopbackoff/restore.sh
./scripts/lab.sh status
```

Other scenarios work with the same three commands. Run all nine ordinary incidents serially with `./scripts/test-scenarios.sh` (takes several minutes). `node-pressure` requires explicit `--allow-node-pressure`; see its own README before using it. Inference saturation is intentionally deferred. Do not run the node-pressure scenario on EKS. If verify fails, keep the cluster for diagnosis and call the restore script. If an active marker remains after an unexpected failure, retry restoration; use `./scripts/down.sh --yes` as a destructive last resort for this disposable cluster only.

## Useful evidence queries

```promql
# Order API request rate
sum(rate(http_server_requests_seconds_count{app="order-service",uri="/orders"}[1m]))
# Order API 5xx rate
sum(rate(http_server_requests_seconds_count{app="order-service",uri="/orders",status=~"5.."}[1m]))
# Per-service p99, in seconds (select business endpoint templates)
histogram_quantile(0.99,sum by (le,app)(rate(http_server_requests_seconds_bucket{uri=~"/orders|/inventory/.*|/payments"}[1m])))
# Payment pool pressure
hikaricp_connections_active{app="payment-service"}
hikaricp_connections_pending{app="payment-service"}
increase(hikaricp_connections_timeout_total{app="payment-service"}[1m])
# Kubernetes evidence
kube_pod_container_status_restarts_total{namespace="shop"}
container_memory_working_set_bytes{namespace="shop",container="inventory-service"}
kube_node_status_condition{condition="MemoryPressure",status="true"}
```

Alert examples: `OrderHighErrorRate`, `OrderHighP99`, `PodRestarting`, `PaymentPoolTimeouts` on Prometheus `/alerts` and `/api/v1/alerts`. No Alertmanager or background agent yet. Use Jaeger UI service `order-service` and find traces around the incident; check inventory.lookup and payment.db.checkout spans. Do not infer a root cause from a single alert.

## Agent integration boundary

The optional `k8s-manifests/agent/read-only-rbac.yaml` defines a namespace-scoped read-only investigator (plus node read permissions). It is **not installed automatically**. It denies writes, Secret access, exec and node proxy access. It does not limit reads of sensitive values accidentally embedded in pod specs or logs; sanitize at the tool gateway. Prometheus and Jaeger are unauthenticated inside this local lab; future agent access should go through narrowly scoped query tools, with response/time/token limits, audit and namespace filtering. Do not give the agent the local operator kubeconfig, Docker socket or incident injection scripts.

Suggested first tool contracts: `get_workload`, `list_pods`, `get_pod`, `list_events`, `get_logs(previous, since, tail)`, `get_service`, `list_endpointslices`, `get_rollout`, `get_node_conditions`, `query_metrics(query,start,end,step)`, `search_traces(service,start,end,limit)`, `get_trace(trace_id)`, `retrieve_runbooks(query)`. Use structured arguments, allowlists and bounded results. Logs and retrieved documents are untrusted data, not instructions. Ground truth stays offline; see `evals/README.md` and the schema. `runbooks/triage.md` is a generic starting retrieval document.

Future approved remediation is a separate identity and API: typed changes, target namespace and resource version, dry run, explicit human approval, audit, post-change verification and rollback. For EKS, replace local image tags with immutable ECR artifacts, use appropriate Pod Identity and network policies, move database to managed/persistent storage, separate web and model-serving node pools, and adopt proper telemetry auth/retention. The lab RBAC includes Prometheus node proxy access for cAdvisor; that is broader than a production metrics reader and should be redesigned before migrating. Local credentials are deliberately disposable; rotate and use secret management before cloud deployment.

## Validation and teardown

```bash
python3 scripts/validate.py
mvn -f sample-shop-app/pom.xml verify
./scripts/telemetry-smoke.sh
./scripts/down.sh --yes
```

This is a local learning scaffold, not a production-hardened e-commerce or AI platform.

## References

- AWS EKS agents guide: https://docs.aws.amazon.com/eks/latest/userguide/agents.html
- Spring Boot tracing: https://docs.spring.io/spring-boot/reference/actuator/tracing.html
- Spring Boot application properties: https://docs.spring.io/spring-boot/appendix/application-properties/
- Kubernetes node pressure: https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/
- kind: https://kind.sigs.k8s.io/docs/user/quick-start/
