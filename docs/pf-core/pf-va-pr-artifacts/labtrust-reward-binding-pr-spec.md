# PF-VA PR Spec — LabTrust: accept reward-binding fixture

- Repo: LabTrust / pcs LabTrust emitters (sibling)
- Pin: `adapters/pcs/fixtures/labtrust-reward-binding/manifest.json`
- PF-Core tag: `pf-core-v0.7.0`

## Goal

LabTrust emitters produce PCS reward evidence envelopes that normalize through `adapters/pcs/reward_binding_adapter.py` to `pf-core.reward_binding_input.v0` with outcome `safe` on the vendored golden.

## Acceptance

```bash
export PYTHONPATH=pf-core/validator:.
python -m pf_core.cli core check-reward-binding \
  --trace adapters/pcs/fixtures/reward-binding/trace_valid.json \
  --reward-evidence adapters/pcs/fixtures/reward-binding/reward_valid.json \
  --artifact-root adapters/pcs/fixtures/reward-binding/artifacts \
  --trust-registry adapters/pcs/fixtures/reward-binding/trusted_keys.json
```

## Non-claims

Fixture acceptance does not prove objective correctness or campaign policy.
