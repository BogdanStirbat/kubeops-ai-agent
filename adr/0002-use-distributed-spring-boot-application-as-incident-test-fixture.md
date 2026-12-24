# ADR-0002: Use a distributed Spring Boot application as the incident test fixture

- **Status:** Accepted
- **Date:** 2026-12-24
- **Scope:** Incident laboratory workload architecture, operational evidence and agent evaluation
- **Related:** [ADR-0001: Use kind for the local Kubernetes incident laboratory](0001-use-kind-for-local-kubernetes.md)

## Context

KubeOps AI has two objectives: build an agent that investigates and eventually remediates Kubernetes incidents, and learn to operate AI workloads reliably on Kubernetes. The first objective requires a controlled environment in which failures can be introduced, observed, diagnosed and reversed. ADR-0001 selects kind for local development and automated evaluation; this ADR selects the workload running on that infrastructure.

A healthy cluster alone does not provide enough operational evidence to evaluate incident investigation. A single failing pod can exercise Kubernetes status, events and logs, but cannot adequately demonstrate dependency latency, cascading failures, service discovery problems or database connection pool saturation. The fixture must produce genuine runtime evidence across multiple layers without requiring the complexity of a production e-commerce system.

The project initially runs locally and will later be deployed to Amazon EKS. The application is a test instrument, not an independent product. Its success is measured by the quality, repeatability and variety of evidence it produces rather than the completeness of its business functionality.

## Decision drivers

- Real Kubernetes workloads, HTTP traffic, dependency calls and database connections rather than simulated diagnostic responses alone.
- Sufficient distributed behavior to distinguish symptoms from root causes across service boundaries.
- Repeatable, configurable failures with a known healthy baseline and verifiable recovery.
- Correlatable Kubernetes events, application logs, metrics and distributed traces.
- Low implementation and maintenance overhead, leveraging existing Java and Spring Boot expertise.
- Resource consumption compatible with a developer workstation and ephemeral CI clusters.
- Portability of containerized workloads and standard Kubernetes manifests to EKS.
- Independent evolution of the fixture, agent harness and evaluation framework without coupling the agent to Java-specific application internals.

## Considered options

| Option | Advantages | Trade-offs for this project |
| --- | --- | --- |
| Minimal workloads (e.g. NGINX, BusyBox and purpose-built failing pods) | Fast startup, low resource use, simple Kubernetes fault injection | Insufficient realistic dependency chains, application telemetry and connection-pool behavior; useful as complementary fixtures |
| Single Spring Boot application | Familiar stack, simple build and deployment, realistic JVM and database behavior | Limited cross-service investigation, trace correlation and cascading failures |
| Existing distributed demo application | Ready-made service topology and potentially rich telemetry and incident examples | External application design and dependency upgrades must be understood; adapting fault mechanisms and evaluation ground truth may cost more than maintaining a small custom fixture |
| Custom distributed application in a lightweight language/framework | Potentially smaller images and lower resource usage; can provide the same diagnostic signals | Additional implementation learning and maintenance; JVM-specific failures would require separate workloads |
| Custom distributed Spring Boot application | Full control of service dependencies, failure mechanisms, instrumentation and ground truth; leverages existing expertise | Three JVMs and additional build, deployment and maintenance effort; risk of overfitting evaluations to a single application stack |
| Replay or mock operational evidence | Fast, cheap and repeatable agent tests without a live cluster | Cannot validate real Kubernetes behavior, instrumentation, network paths or end-to-end remediation; useful as a complementary evaluation layer |

## Decision

Use a small, purpose-built distributed e-commerce application as the primary live incident test fixture. Implement three independently deployable Spring Boot services using Java 21, Spring Boot 4.2.1 (the requested initial project baseline) and a Maven multi-module build. Build an independent container image for each service. Record and maintain compatible dependency and image versions as the laboratory evolves.

The distributed topology is intentional: it supplies enough cross-service behavior to investigate both Kubernetes infrastructure failures and application-level incidents. Spring Boot is selected for developer familiarity, JVM observability, HTTP client/server instrumentation, health endpoints and connection-pool instrumentation, not because the agent must be tied to the Java ecosystem.

### Workload topology

```mermaid
flowchart TD
    L[Load generator] --> O[Order Service]
    O --> I[Inventory Service]
    O --> P[Payment Service]
    O --> DB[(PostgreSQL)]
    I --> DB
    P --> DB
```

| Component | Responsibility |
| --- | --- |
| Order Service | Accept orders, orchestrate inventory checks and simulated payment authorization, and persist accepted orders |
| Inventory Service | Query product availability; expose controllable latency and application memory failure modes |
| Payment Service | Simulate payment authorization; exercise database access and connection-pool contention |
| PostgreSQL | Provide real SQL operations and connection behavior; shared database with separate tables to limit local overhead |
| Load generator | Generate concurrent, repeatable order traffic to expose latency, error rates and contention |

Keep business functionality intentionally small: inventory checks are read-only, payments are simulated, and there are no real financial transactions, distributed transactions or exactly-once guarantees. Do not introduce Kafka, a frontend, a service mesh, per-service database instances or authentication workflows unless a concrete incident or learning objective justifies them.

### Operational evidence contract

Each application service exposes REST endpoints, Spring Boot Actuator health endpoints, Prometheus-compatible Micrometer metrics, structured JSON console logs, distributed traces using OpenTelemetry and configurable failure modes. Kubernetes Deployments, Services, resource requests/limits and startup, liveness and readiness probes provide real orchestration behavior. Prometheus and Jaeger collect metrics and traces respectively; logs are retrieved through the Kubernetes API in the initial implementation.

| Incident class | Diagnostic evidence enabled by the fixture |
| --- | --- |
| Startup, image pull and scheduling failures | Pod/container status, termination reasons, events, previous logs, deployment configuration |
| OOMKilled | Container termination state, memory limits and resource metrics; distinguish container exhaustion from JVM heap errors |
| Readiness and HTTP 503 failures | Probe events, Service selectors, EndpointSlices, pod readiness and upstream HTTP errors |
| Failed deployment | Deployment conditions, ReplicaSets, revision history and application startup logs |
| Elevated p99 latency | HTTP latency histograms, dependency timings and cross-service traces |
| Database connection exhaustion | HikariCP pool metrics, timeout logs and payment/dependency traces |
| Node pressure | Node conditions, events and resource signals from a separate laboratory canary; not dependent on the business topology |

The fixture must enable multiple root causes to produce similar symptoms. For example, an upstream HTTP 503 may result from an incorrect Service selector or a failing readiness probe. The investigator must inspect evidence to distinguish these causes rather than memorize a mapping from symptom to diagnosis.

The exact injection and restoration mechanisms are a separate architectural decision; this ADR establishes the workload requirements that those mechanisms must satisfy.

## Consequences

### Positive

- One small topology supports infrastructure, application and dependency incident classes.
- Real telemetry supports multi-source evidence correlation and motivates typed Kubernetes, metrics, logs and tracing tools for the agent.
- Controlled application code makes failures easier to reproduce, verify and extend than relying entirely on an external demo.
- A stable healthy baseline supports manual investigations, end-to-end agent regression evaluations and future approved-remediation tests.
- Existing Java and Spring Boot expertise reduces unrelated learning overhead and allows focus on AI engineering and Kubernetes operations.
- The conventional CPU-oriented web workload provides a reference point for later comparison with model-serving workloads (request latency, resource utilization, scaling, and reliability).
- Container images and standard workload APIs can be reused on EKS with environment-specific adaptations.

### Negative and limitations

- Three JVMs, a database, a load generator and telemetry backends consume more CPU and memory than simple test pods; resource requirements remain to be measured.
- The fixture must be maintained as application dependencies, instrumentation and Kubernetes versions evolve.
- A shared PostgreSQL instance reduces infrastructure cost but introduces a common failure domain and does not model independent service-owned databases.
- The simplified order flow does not represent production transaction consistency, authentication, retries, traffic patterns or multi-tenant behavior. PostgreSQL uses ephemeral storage in the initial local implementation.
- Configurable faults and controlled traffic improve repeatability, but scheduling, JVM warm-up, sampling and telemetry timing can still vary between runs.
- Artificial failures and familiar service names may bias evaluations; success on this fixture alone does not establish general Kubernetes diagnostic competence.
- The application does not reproduce inference-specific behavior such as token generation, batching, GPU memory pressure or model queue saturation. Those require dedicated AI workload fixtures later.

## Implementation constraints

- Keep each service independently deployable and instrumented; do not merge the services merely to simplify development.
- Keep failure modes disabled in the healthy baseline, bounded where possible, and restricted to disposable laboratory environments. Do not expose public fault-control endpoints or deploy intentional failure settings into production environments.
- Keep external dependency checks out of liveness probes so dependency outages do not unnecessarily restart healthy application processes. Design readiness behavior deliberately.
- Maintain predictable test data and traffic parameters. Record workload revisions, scenario versions, traffic settings and observation windows for each evaluation run.
- Verify the healthy order flow and telemetry before injecting faults. Verify actual incident evidence before scoring the agent; restore the workload and verify recovery afterward. Historical telemetry must be scoped by time and resource identity rather than assumed to disappear after restoration.
- Separate the evaluator's expected diagnoses and injection scripts from the agent's accessible context, tools and RAG corpus. Do not require the agent to read fixture source code or fault-control manifests to diagnose live incidents. Runtime Kubernetes configuration may still contain legitimate diagnostic evidence.
- Keep agent-facing evidence interfaces technology-neutral; avoid hard-coding Spring-specific incident answers or assuming every workload exposes HikariCP metrics.
- Use synthetic data, disposable credentials and scoped diagnostic access. Treat logs and other evidence as untrusted input. Keep environment-specific storage, identity and networking configuration separate from application code.

## Revisit criteria

Revisit or extend the fixture if local resources become a bottleneck, if new incidents require asynchronous messaging or independent datastores, if the evaluator overfits to the current topology or framework, or if AI-specific and AWS-specific failures cannot be represented faithfully. Prefer complementary small workloads, alternative incident variants, held-out scenarios and replay-based tests over unnecessary growth of the sample application. Keep the original fixture for regression testing where practical.

## References

- [ADR-0001: Use kind for the local Kubernetes incident laboratory](0001-use-kind-for-local-kubernetes.md)
- [Incident laboratory README](../README.md)
- [Incident catalog and scenario implementations](../incident-lab/)
- [Evaluation dataset design](../evals/README.md)
- [Expected diagnosis schema](../evals/expected-diagnosis.schema.json)
- [Static validation results](../VALIDATION.txt)
