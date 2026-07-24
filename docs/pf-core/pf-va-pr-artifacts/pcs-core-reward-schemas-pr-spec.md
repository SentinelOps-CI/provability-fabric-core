# PF-VA PR Spec — pcs-core: upstream mirrored reward schemas

- Repo: pcs-core (sibling)
- Pin: local mirrors under `adapters/pcs/schemas/` (see `SCHEMA_PINS.json`)
- PF-Core tag: `pf-core-v0.7.0`

## Goal

Upstream the mirrored PCS schemas (`reward_evidence_envelope`, `verifier_profile`, `environment_profile`, `verification_result`, `authority_record`) so pcs-core remains the portable evidence standard. PF-Core must not invent a second portable layout under `pf-core/schemas/`.

## Acceptance

```bash
# In pcs-core after merge: schema ids match mirrors; digests documented.
# In PF-Core: adapters/pcs tests remain offline on vendored fixtures.
export PYTHONPATH=pf-core/validator:.
pytest adapters/pcs/tests pf-core/validator/tests/test_reward_binding.py -q
```

## Non-claims

Schema upstream does not imply reward correctness or verifier accuracy.
