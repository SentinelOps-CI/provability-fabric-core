# PF-VA-00 Baseline Pins

Recorded when the reward-binding claim-boundary work opened. No semantic extension in this packet.

| Pin | Value |
|-----|-------|
| Base commit | `629984cb62b9d4b2281d36062a2979198ba61c82` |
| Lean toolchain | `leanprover/lean4:v4.14.0` (`pf-core/lean/lean-toolchain`) |
| Python | 3.12+ (CI); local may be 3.13 |
| Prior release | `pf-core/VERSION` = `0.6.0` |
| Trusted gate | `make pf-core-trusted` |

## Windows note

As documented in `phase7-status.md`, some Windows shells lack `lake` on PATH. Prefer `pf-core/scripts/pf-core-trusted.ps1` for schema/fixtures/audit/Python gates; defer full `lake build` to Linux CI when Lean is unavailable. This workspace has elan/`lake` available and should run Lean locally when possible.

## Modules reserved for later PRs (not changed in VA-00)

| Zone | Paths |
|------|-------|
| Trusted Lean | `PFCore/RewardBinding.lean`, `RewardBindingCertificate.lean`, `RewardBindingReplay.lean`; `Assumption.lean` A11–A14; `Soundness.lean` |
| Trusted schemas | `reward_binding_input.schema.json`, `reward_binding_decision.schema.json`, `reward_binding_certificate.schema.json` |
| Trusted runtime | `pf_core/reward_binding.py`, `pf_core/reward_binding_emit.py`; CLI registration |
| Untrusted | `adapters/pcs/schemas/`, `adapters/pcs/reward_binding_adapter.py`, fixtures |

## Rollback

Revert ADR + baseline + claim/trusted-boundary/audit phrase docs only.
