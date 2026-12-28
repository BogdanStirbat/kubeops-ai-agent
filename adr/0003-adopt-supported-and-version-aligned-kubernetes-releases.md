# ADR-0003: Adopt supported and version-aligned Kubernetes releases for local development and testing

- **Status:** Accepted 
- **Date:** 2026-12-28
- **Scope:** Kubernetes version selection, infrastructure compatibility, local development and CI evaluation, and future EKS alignment
- **Related:** [ADR-0001: Use kind for the local Kubernetes incident laboratory](0001-use-kind-for-local-kubernetes.md), [ADR-0002: Use a distributed Spring Boot application as the incident test fixture](0002-use-distributed-spring-boot-application-as-incident-test-fixture.md)

## Context

KubeOps AI uses a local kind cluster to reproduce Kubernetes incidents, collect operational evidence and evaluate an AI agent's diagnostic capabilities. The cluster hosts the distributed Spring Boot application, PostgreSQL, a load generator and observability infrastructure. Amazon EKS is the eventual cloud deployment target.

Kubernetes is both the platform on which the workloads run and part of the system under investigation. Changes to Kubernetes and its associated tools can affect API availability, workload conditions, scheduling events, eviction behavior, telemetry and ultimately agent evaluation results.

Reproducibility requires identifying and controlling versions, not retaining obsolete software. We need a version selection and upgrade strategy that balances operational relevance, maintainability, compatibility with EKS and repeatability of agent evaluations.

## Decision drivers

- Keep the default laboratory on an actively supported upstream Kubernetes minor release.
- Prefer versions available under Amazon EKS standard support to reduce future migration differences and avoid making extended support the default target.
- Maintain compatible kind, node image, kubectl and kube-state-metrics versions.
- Establish an explicit, repeatable infrastructure baseline across local development and CI.
- Preserve the validity of incident scenarios and agent evaluation datasets across upgrades.
- Avoid exposing the project to unnecessary compatibility or security risks from obsolete releases or unvalidated bleeding-edge versions.
- Keep version upgrades manageable, auditable and reversible without turning every dependency patch into an architectural decision.

## Considered options

| Option | Advantages | Trade-offs for this project |
| --- | --- | --- |
| Always adopt the newest available versions | Early access to capabilities and fixes | Newly released Kubernetes versions may not yet be available on EKS or have compatible kind images and observability components; frequent changes can destabilize evaluations |
| Retain a fixed historical baseline | Stable experimental inputs and fewer immediate changes | Upstream fixes cease at end of life; increasing divergence from current Kubernetes and EKS behavior |
| Select versions independently for each environment | Flexibility to accommodate platform-specific capabilities | Reduced comparability of evaluation results; larger compatibility matrix and maintenance burden |
| Adopt supported, compatible and explicitly pinned releases | Balances operational relevance, portability and reproducibility; allows planned upgrades | Requires periodic lifecycle review, compatibility checks and regression testing |

## Decision

Adopt supported, compatible and explicitly pinned Kubernetes releases as the default laboratory baseline. Use the same Kubernetes **minor version** across local kind clusters and CI, and target the same minor version on EKS wherever practical. The local cluster remains disposable; exact EKS patch and platform versions will be managed according to AWS's support model.

The policy applies to the Kubernetes API server, kubelets, kind, kubectl and kube-state-metrics. It does not imply that these components share identical version numbers or release schedules. Each has its own lifecycle and compatibility contract.

### Version selection policy

1. Select an actively supported upstream Kubernetes minor version that is also available under Amazon EKS standard support at the time of selection. Consider the remaining support horizon and time needed to complete validation.
2. Prefer an established, supported release with a compatible ecosystem over automatically selecting the newest minor version. A newer release may be selected when a concrete capability requires it and the compatibility checks pass.
3. Select a kind release that officially publishes a compatible node image. Pin the exact Kubernetes node image tag and SHA-256 digest; do not rely on kind's changing default image.
4. Pin the kubectl version used in CI and document the expected local client version. Prefer the same minor as the API server while respecting the official Kubernetes version-skew policy; patch numbers need not be identical.
5. Select and pin kube-state-metrics using its documented Kubernetes client-library compatibility, release notes and available metrics. A matching client-library minor is a useful starting point, not proof of runtime compatibility.
6. Align the local and CI versions exactly where practical. Validate EKS-specific behavior separately and explicitly document any temporary version divergence.
7. Do not select end-of-life releases as the default development or evaluation environment. Retain them only for deliberately isolated, documented legacy compatibility experiments when justified.

### Initial proposed version baseline

As of 2026-12-28, the initial candidate is:

| Component  | Proposed baseline | Rationale |
| ---  | --- | --- |
| kind  | v0.33.0 | Official release provides a Kubernetes 1.36.4 node image |
| Kubernetes | v1.36.4 | Supported minor release available on EKS; exact node image published for the selected kind release |
| kubectl  | v1.36.8 | Same minor as the API server; use the documented patch for local development and pin it in CI |
| kube-state-metrics | v2.20.0 | Built against Kubernetes 1.36 client libraries; compatible metrics must be verified |

The proposed kind node image is:

```text
kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed
```

Kubernetes 1.36 was released on EKS on June 2, 2026, and is scheduled to leave EKS standard support on August 2, 2027. Its upstream end-of-life date is June 28, 2027. These are distinct support schedules and should be rechecked before subsequent upgrades. Kubernetes 1.36.8 is the latest upstream patch at the time of this decision, but 1.36.4 is the explicitly published node image for the selected kind release. Prefer a newer supported patch image when an appropriate official image becomes available and passes validation.

These version numbers represent an implementation baseline, not permanent architectural constraints.

### Evaluation reproducibility

Store the actual runtime infrastructure versions with each live incident evaluation result. At minimum, capture the provisioning tool version, API server and relevant kubelet versions, node image reference, client version and versions of observability components used to collect evidence. Also record workload revisions, scenario and rubric versions, model and agent versions, and the observation time window.

For example, the following illustrates proposed evaluation metadata (not a measured result):

```json
{
  "environment": {
    "type": "kind",
    "kindVersion": "v0.33.0",
    "kubernetesVersion": "v1.36.4",
    "kubeletVersion": "v1.36.4",
    "kubectlVersion": "v1.36.8",
    "kubeStateMetricsVersion": "v2.20.0",
    "nodeImage": "kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed"
  },
  "evaluation": {
    "scenarioId": "INC-001",
    "scenarioVersion": "1.0",
    "agentVersion": "0.1.0"
  }
}
```

When a regression occurs after an infrastructure upgrade, distinguish changes in agent behavior from changes in the incident fixture, Kubernetes API, telemetry collection and verification logic. Prefer semantic evidence checks (e.g. resource conditions and structured reasons) to exact event-message matches where possible.

## Consequences

### Positive

- Local development and CI share a controlled, versioned Kubernetes baseline.
- Agent evaluations remain more comparable and traceable across infrastructure changes.
- Supported Kubernetes releases provide a more relevant learning and testing environment.
- Compatibility checks reduce surprises when migrating Kubernetes API-based tools and manifests to EKS.
- Explicit version pins prevent unintended upgrades and make historical experiments easier to reproduce.
- Regular, controlled upgrades provide opportunities to learn Kubernetes lifecycle management and regression testing.

### Negative and limitations

- Version pins require maintenance; even a supported minor can contain an outdated patch, and a digest does not guarantee security.
- A supported upstream version is not necessarily supported by every add-on or cloud integration. Compatibility still requires testing.
- Kubernetes, kind and kube-state-metrics have different release schedules; a compatible node image may lag the latest Kubernetes patch.
- Infrastructure upgrades can invalidate expected evidence, PromQL queries, event-message assertions or incident timings.
- Exact version alignment does not reproduce EKS networking, identity, node lifecycle, storage, managed control-plane behavior or AWS-specific features.
- Repeating full incident suites and maintaining historical evaluation metadata add time and operational overhead.

## Implementation constraints

- Keep the selected versions and image digests in version-controlled provisioning and CI configuration. Keep documentation consistent with those pins.
- Review release notes, published node images, Kubernetes version skew, upstream and EKS lifecycle dates, and kube-state-metrics compatibility before accepting an upgrade.
- Do not silently reuse a cluster running a different Kubernetes version. Verify the API server and kubelet versions before deploying workloads or performing version-specific evaluations.
- For local upgrades, prefer provisioning a fresh disposable cluster with the new pinned image rather than upgrading an existing lab in place. Export any required evaluation evidence and logs before destroying a cluster; never automatically delete an existing cluster to change versions.
- Revalidate healthy application behavior, Prometheus scraping (including Kubernetes state and container metrics), distributed tracing, incident injection, expected diagnostic evidence and restoration. Validate node pressure separately under the constraints of ADR-0001.
- Review actual metric names, types and labels after updating kube-state-metrics; avoid changing the evaluation oracle simply to make a failing test pass.
- Use the existing CI integration workflow to test candidate changes on a fresh cluster. Record the outcome and update the baseline only after acceptance.
- Periodically review support dates and security fixes, and plan upgrades before the current baseline reaches upstream or EKS standard end of support. Do not assume extended EKS support is equivalent to upstream support.
- Routine compatible patch/minor upgrades that follow this policy require configuration updates and documented regression validation, not a new ADR. Create a new or superseding ADR for material changes to the version strategy, such as abandoning alignment or introducing a multi-version evaluation matrix.

## Validation and revisit criteria

The Kubernetes 1.36 candidate was prepared against the original repository in a temporary copy. Patch applicability, YAML and XML parsing, Bash and Python syntax, all ten scenario JSON schemas and healthy-manifest consistency passed. The original repository has not been changed. Runtime validation is pending because the generation environment has no Docker daemon, kind, kubectl or Maven.

Accept the initial baseline when the target Ubuntu workstation and CI demonstrate:

- A fresh three-node kind cluster with the selected API server and kubelet versions, Ready nodes and expected labels and taints.
- Successful Maven builds, local image imports and deployment of all laboratory workloads.
- Healthy order processing, Prometheus application, Kubernetes state and container metrics, and cross-service distributed traces.
- Repeatable injection, verification and restoration of the nine ordinary incident scenarios, without relying on stale telemetry or historical events.
- Separate successful verification and recovery of the opt-in node-pressure scenario where the local runtime permits it.
- Recorded version and evaluation evidence suitable for comparison with subsequent runs.

If validation fails, investigate and correct the compatibility issue or select an alternative supported baseline. Do not claim runtime compatibility solely from documentation or static checks.

Revisit the strategy if EKS availability diverges from upstream support, if a new Kubernetes feature is required for AI workloads, if compatibility regressions prevent reliable evaluations, or if supporting multiple Kubernetes releases becomes an explicit product requirement. The architecture must remain adaptable as the laboratory evolves into an EKS-hosted AI reliability platform.

## References

- [ADR-0001: Use kind for the local Kubernetes incident laboratory](0001-use-kind-for-local-kubernetes.md)
- [ADR-0002: Use a distributed Spring Boot application as the incident test fixture](0002-use-distributed-spring-boot-application-as-incident-test-fixture.md)
- [Kubernetes releases and support lifecycle](https://kubernetes.io/releases/)
- [Kubernetes 1.36 release status](https://kubernetes.io/releases/1.36/)
- [Kubernetes version skew policy](https://kubernetes.io/releases/version-skew-policy/)
- [kind v0.33.0 release and published node images](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0)
- [kube-state-metrics v2.20.0 release notes](https://github.com/kubernetes/kube-state-metrics/releases/tag/v2.20.0)
- [kube-state-metrics documentation and compatibility information](https://github.com/kubernetes/kube-state-metrics)
- [Amazon EKS Kubernetes version lifecycle](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [Incident laboratory README](../README.md)
