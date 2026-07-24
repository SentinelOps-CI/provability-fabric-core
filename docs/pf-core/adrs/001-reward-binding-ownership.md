# ADR-001: Reward-binding ownership

- Status: Accepted
- Date: 2026-07-24
- Baseline: `629984cb62b9d4b2281d36062a2979198ba61c82`, Lean `4.14.0`, Python `3.12+`

## Context

Reward evidence arrives as portable PCS-shaped JSON (envelopes, verifier profiles, environment profiles, authority records). PF-Core already owns trace safety (`TraceSafe` / `EffectKind`) and must not become an RL/judge platform. Downstream OVK may later invoke checkers against pinned verifier profiles; LabTrust may emit reward-binding fixtures.

## Decision

1. **PCS owns portable evidence layout.** Mirrored immutable schemas live under untrusted `adapters/pcs/schemas/`. Upstream to pcs-core via companion tickets; do not invent a second portable evidence standard inside `pf-core/schemas/`.
2. **PF-Core owns normalized reward-binding predicates** on `RewardBindingInput`: `RewardBoundToTrace`, `VerifierConfigurationPinned`, `EvidenceChainClosed`, `RewardIssuerAuthorized`, and composite `RewardBindingSafe`. Parallel surface — do **not** fold into `TraceSafe` / `EffectKind`.
3. **Adapters are untrusted.** `adapters/pcs/reward_binding_adapter.py` validates PCS JSON, checks integrity envelopes against operator-pinned trust keys, resolves artifacts, and emits typed `RewardBindingInput` plus a mapping report. Adapter acceptance is never predicate truth.
4. **New certificate schema only.** Emit `pf-core.reward_binding_certificate.v0`. Never mutate `pf-core.certificate.v0`.
5. **OVK / LabTrust** consume local fixtures and companion PR specs; sibling merges do not block PF-Core merge.

## Consequences

- Trusted modules added in later PRs: Lean `RewardBinding*.lean`, schemas `reward_binding_*.schema.json`, runtime `reward_binding.py` / `reward_binding_emit.py`, CLI `check-reward-binding` / `emit-reward-binding-certificate` / `replay-reward-binding`.
- Assumptions A11–A14 document digest identity, catalog fidelity, trust-root pins, and authority bit supply.
- Claim headline is binding under declared assumptions — not objective correctness or verifier accuracy.

## Non-claims (forbidden upgrades)

This ADR does not authorize claims of: objective correctness, verifier accuracy, environment fidelity, "safe reward", "verified objective", campaign orchestration, LLM judges, policy optimization, or deployment safety.

## Rollback

Revert this ADR and related docs only (PF-VA-00). No semantic code lands in VA-00.
