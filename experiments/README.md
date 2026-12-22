# Experiments

Protocols, controls, measurements, and reproduction commands.

## Accepted protocol and implementation

- [CIR-01-EXP-001 v1.2.0](protocols/CIR-01-EXP-001-v1.2.md) — accepted protocol, merged at `1b848a77b0d19265e0bc80fad84e755895f6d878`.
- [CIR-01-EXP-001 v1.0.0](protocols/CIR-01-EXP-001.md) and [v1.1.0](protocols/CIR-01-EXP-001-v1.1.md) — historical versions; unchanged.
- [CIR-01-CC-001 v1.0.0](protocols/CIR-01-CC-001.md) — conservative whole-repository reference; unchanged.
- [CIR-01-DC-001 v1.0.0](protocols/CIR-01-DC-001.md) — prior specification; unchanged.
- [CIR-01-DC-001 v1.1.0](protocols/CIR-01-DC-001-v1.1.md) — accepted predictive per-test closure specification.
- [CIR-01-TRACER-ELIGIBILITY-001](evidence/CIR-01-TRACER-ELIGIBILITY-001.md) — selected-event capture, synthetic REUSE control, and current prediction-eligibility boundary.
- [PROTOCOL-REVIEW-001](../reviews/CIR-01-EXP-001-PROTOCOL-REVIEW-001.md), [PROTOCOL-REVIEW-002](../reviews/CIR-01-EXP-001-PROTOCOL-REVIEW-002.md), and [PROTOCOL-REVIEW-003](../reviews/CIR-01-EXP-001-PROTOCOL-REVIEW-003.md) — review records; distinguish supplied review text from authenticated GitHub review objects where applicable.

## Experimental implementation repository

- [CIR-01-RELAY-CI-BASELINE-001](evidence/CIR-01-RELAY-CI-BASELINE-001/README.md) — [`CentralInfraResearch/CIC_Relay`](https://github.com/CentralInfraResearch/CIC_Relay), a GitHub fork of `CentralInfraCore/CIC_Relay` at `0854798cbb4d72a4a3a91dbe937ccd8d0ac2881a`, kept separate from this repository as the experimental implementation for a Merkle CI study on a real CI system. Actions are off in the fork; the record fixes the source's current pipeline graph, critical path, concurrency, runner times and raw evidence. No experiment has run. Changing the source repository and re-integration are HOLD.

Registration: [CIR-05-CASE-004 / research-core #6](https://github.com/CentralInfraResearch/research-core/issues/6). The protocol design is accepted; implementation and synthetic conformance remain under development. Confirmatory measurement has not started. `CIR-01-C001` remains `proposed`.
