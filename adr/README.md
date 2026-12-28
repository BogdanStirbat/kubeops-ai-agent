# Architecture Decision Records (ADRs)

This directory records architecturally significant decisions for KubeOps AI and its Kubernetes incident laboratory. Each ADR captures the context, alternatives, rationale, trade-offs and conditions under which a decision should be reconsidered.

## Project objectives

- Build an AI agent that investigates Kubernetes incidents, correlates operational evidence, recommends remediation and eventually executes authorized changes.
- Learn to reliably operate AI workloads on Kubernetes, including model serving, observability, security, scaling and inference costs.

Decisions should support these objectives, with particular attention to reproducibility, evaluation reliability, security, maintainability and portability from local kind clusters to Amazon EKS.

## Decision index

| ADR | Decision | Status |
| --- | --- | --- |
| [0001](0001-use-kind-for-local-kubernetes.md) | Use kind for the local Kubernetes incident laboratory | Accepted |
| [0002](0002-use-distributed-spring-boot-application-as-incident-test-fixture.md) | Use a distributed Spring Boot application as the incident test fixture | Accepted |
| [0003](0003-adopt-supported-and-version-aligned-kubernetes-releases.md) | Adopt supported and version-aligned Kubernetes releases for local development and testing | Accepted |

## When to create an ADR

Create an ADR when a decision has lasting architectural consequences, such as selecting a platform or framework, defining service boundaries, choosing an incident injection strategy, designing agent tools and authorization boundaries, or establishing an evaluation strategy. Record significant trade-offs and constraints, not every implementation detail.

Routine bug fixes, minor refactorings, formatting changes and ordinary dependency patches generally do not require ADRs unless they change an architectural assumption or constraint.

## Conventions

- Use Markdown and sequential four-digit identifiers, starting at `0001`.
- Name files `NNNN-short-decision-title.md`, using lowercase kebab-case.
- Use a decision-oriented title, such as `Use kind for the local Kubernetes incident laboratory`.
- Use ISO dates (`YYYY-MM-DD`) and relative links to related ADRs.
- Copy [template.md](template.md) for a new record. Keep it focused on one decision; omit optional sections if they add no value.
- Include credible alternatives (including retaining the current approach where relevant), consequences, and validation or revisit criteria. Distinguish assumptions from measured results.
- Add each new ADR to the index and keep its status synchronized with the record.

## Decision lifecycle

| Status | Meaning |
| --- | --- |
| Proposed | Under consideration or awaiting agreed acceptance criteria. |
| Accepted | The decision has been approved and its stated acceptance criteria met. |
| Rejected | Considered but not adopted; retain the rationale. |
| Deprecated | No longer recommended, without necessarily having a replacement decision. |
| Superseded | Replaced by a later ADR; link to the replacement. |

An implementation can exist while its ADR remains Proposed, for example when runtime validation is still pending. Acceptance criteria should be proportionate to the decision; not every ADR needs an integration test.

## Updating decisions

Proposed ADRs may be revised as evidence becomes available. Once accepted, preserve their original reasoning and context. Correct factual errors transparently, and update status or cross-links as needed. For a material change to an accepted decision, create a new ADR and mark the previous one Superseded with a link to the replacement. Never reuse an identifier.

## Adding an ADR

1. Copy `template.md` to the next numbered filename.
2. Describe the problem, decision drivers and viable alternatives.
3. Record the decision, consequences, implementation constraints and validation criteria.
4. Add the record to the index with its current status.
5. Commit it with the relevant architectural change where practical.

ADRs are decision records, not deployment guides, runbooks or a roadmap. Link to those documents instead of duplicating them. Keep credentials, secrets and sensitive operational evidence out of ADRs.
