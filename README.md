# KubeOps AI Agent

Kubernetes Operations & Incident Response Agent.

This project is intended to be a cloud-native AI system that investigates Kubernetes incidents, correlates operational evidence, identifies probable root causes, recommends remediation and eventually executes approved infrastructure changes.


## Project structure

```
kubeops-ai-agent/
├── adr/
├── kubeops-incident-lab/
│   ├── sample-shop-app/
│   ├── README.md
├── README.md
```

### adr
Architecturally significant decisions are documented as Architecture Decision Records (ADRs).

Each ADR captures the context, considered alternatives, decision rationale, consequences, and validation criteria.

See [Architecture Decision Records](adr/README.md) for the complete decision history.

### kubeops-incident-lab
The kubeops-incident-lab contains the `sample-shop-app`, a sample distributed Spring Boot app used for testing the KubeOps AI Agent.
The `sample-shop-app` is deployed on Kubernetes. Several scripts trigger pre-defined incident scenario, and KubeOps AI Agent will investigate the failures.


## Disclaimer

KubeOps AI Agent is an independent, non-commercial personal engineering project undertaken for learning, experimentation, and professional development in AI Engineering, AI Platform Engineering, distributed systems, platform engineering and cloud-native technologies.

This project is developed entirely on personal time, using personally owned equipment, independently funded cloud infrastructure, and publicly available resources.

No employer-proprietary source code, confidential information, internal documentation, customer data, or non-public intellectual property is used in this project.

This project is not affiliated with, sponsored by, or endorsed by my employer. All views, opinions, and technical decisions are my own.

This software is experimental and intended for educational and research purposes.
