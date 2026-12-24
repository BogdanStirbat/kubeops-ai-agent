# ADR-0001: Use kind for the local Kubernetes incident laboratory

- **Status:** Accepted
- **Date:** 2026-12-24
- **Scope:** Local development, incident simulation and CI evaluation

## Context

KubeOps AI has two objectives: build an agent that diagnoses and eventually remediates Kubernetes incidents, and learn to operate AI workloads reliably on Kubernetes. The initial laboratory hosts an Order, Inventory and Payment Spring Boot application, PostgreSQL, a load generator and observability infrastructure. The agent will investigate live evidence from the Kubernetes API, logs, metrics and traces. Incident injection, verification and restoration will provide ground truth for future automated evaluations.

The CI/CD pipeline is planned to create a reproducible environment, to insert the faults, in order to evaluate the KubeOps AI agent. In case the KubeOps AI agent response is not the expected one, the CI/CD pipeline should break the build.

## Decision drivers

- Repeatable, version-controlled cluster topology and Kubernetes versions.
- Standard Kubernetes API and component behavior for diagnostic tools.
- Automated cluster creation, incident injection, restoration and deletion in CI.
- Multiple logical nodes, including a dedicated worker for node-pressure experiments.
- Access to node-level components and logs during controlled experiments.
- Low host setup overhead and portability of workload manifests to EKS.
- Resource consumption compatible with a developer workstation.

## Considered options

| Option | Advantages | Trade-offs for this project |
| --- | --- | --- |
| kind | Containerized nodes, kubeadm bootstrap, YAML topology, image pinning, local image import, testing-oriented lifecycle | Shared host kernel/resources; limited production infrastructure fidelity; no cloud integrations by default |
| Minikube | Standard Kubernetes, Docker and VM drivers, multi-node support, profiles, addons | Comparable capabilities; more driver/addon choices to standardize; VM driver may be preferable for physical-node-like experiments |
| K3s | Lightweight distribution, simple installation, multi-node and production/edge support | Integrated control-plane packaging, default SQLite in single-server mode and bundled components introduce differences; direct host installation is less suited to disposable single-workstation clusters |
| K3d | Containerized multi-node clusters, easy lifecycle, lightweight K3s foundation | Retains K3s packaging and defaults, with an additional K3d networking/lifecycle layer |
| MicroK8s | Convenient Ubuntu installation, addons, multi-node and HA capabilities | Typical Snap installation manages host services; a multi-node disposable lab on one workstation requires additional node environments and orchestration |

## Decision

Use kind (Kubernetes IN Docker) as the default local Kubernetes provisioning tool for the KubeOps AI incident laboratory.

Kind is selected because its testing-oriented design, declarative multi-node configuration, kubeadm-based Kubernetes nodes and automated cluster lifecycle align with the project's requirements for reproducible incident simulation and automated AI agent evaluation.

The local Kubernetes cluster will consist of one control-plane node, one application worker and one dedicated worker for node-pressure experiments.

Cluster topology and Kubernetes versions will be version-controlled to establish a consistent infrastructure baseline across local development and CI environments.

Minikube, K3s, K3d and MicroK8s were considered viable alternatives. However, kind offers the preferred combination of conventional Kubernetes component behavior, disposable infrastructure, configuration as code and automated testing capabilities.

Kind will be used for local development and Kubernetes API-level regression evaluations. Amazon EKS will remain the target environment for cloud-specific infrastructure, production-oriented AI workloads, scalability, security and inference cost experiments.

The decision does not imply that kind reproduces all characteristics of Amazon EKS. Cloud-specific behavior and experiments requiring stronger node isolation must be validated in appropriate environments.

## Consequences

### Positive

- The same cluster definition can be used locally and in CI.
- A clean cluster can be provisioned for a suite or an isolated experiment.
- Standard Kubernetes objects, conditions, events, probes, logs and scheduling behavior can be investigated without introducing K3s-specific packaging.
- Existing Docker workflows can build images and import them into the cluster without a cloud registry.
- Node containers permit inspection of kubelet and containerd for laboratory debugging.
- Most workload manifests and Kubernetes API-based diagnostic tools can be reused on EKS.

### Negative and limitations

- All nodes share the host kernel and physical resources. Taints provide scheduling separation, not a physical or security isolation boundary.
- Node-pressure and eviction behavior is affected by host cgroups, runtime settings and shared resource contention. The current threshold-based experiment is not genuine host exhaustion.
- kind networking, storage, load balancing, authentication and control-plane access do not reproduce EKS. AWS VPC CNI, IAM/Pod Identity, EBS/EFS, managed node groups and cloud load balancers require separate validation.
- Cluster deletion discards cluster-local state. Diagnostic evidence and evaluation results must be exported first.
- Startup time, resource use and scenario success rates have not yet been benchmarked on the target workstation.
- Local image imports and node-level scripts are kind-specific; newer Docker or Kubernetes releases may require compatibility changes.

## Implementation constraints

- Keep kind-specific provisioning and node fault injection separate from portable Kubernetes manifests and agent tools.
- Use explicit cluster contexts and namespace restrictions; fault-injection scripts must refuse non-laboratory targets.
- Keep node-pressure experiments opt-in, bounded and reversible. Do not grant the AI agent Docker socket access, arbitrary node shell access or cluster-admin merely because the lab runs locally.
- Pin versions and relevant image digests; record cluster version, scenario version, workload revision and telemetry window alongside evaluation results.
- Verify healthy state before injection, verify the expected failure before agent evaluation, export evidence, restore and verify recovery. Recreate the cluster when restoration cannot establish a clean baseline.

## Revisit criteria

Revisit if resource limits prevent useful local evaluation, if experiments require independent kernels or stronger node isolation (consider VM-backed Minikube or dedicated VMs), or if GPU, AWS networking, identity, storage or autoscaling behavior requires an EKS test environment. Keep kind for API-level regression tests where practical even after EKS is introduced.

## References

- [kind design principles](https://kind.sigs.k8s.io/docs/design/principles/)
- [kind configuration](https://kind.sigs.k8s.io/docs/user/configuration/)
- [kind quick start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [Minikube multi-node clusters](https://minikube.sigs.k8s.io/docs/tutorials/multi_node/)
- [Minikube drivers and features](https://minikube.sigs.k8s.io/docs/)
- [K3s architecture](https://docs.k3s.io/architecture)
- [K3s packaged components](https://docs.k3s.io/installation/packaged-components)
- [K3d documentation](https://k3d.io/stable/)
- [MicroK8s getting started](https://canonical.com/microk8s/docs/getting-started)
- [MicroK8s clustering](https://canonical.com/microk8s/docs/clustering)
- [EKS VPC and subnet considerations](https://docs.aws.amazon.com/eks/latest/best-practices/subnets.html)
