# PF-Core 0.7.0 Proof Inventory (Reward Binding)

Release tag: `pf-core-v0.7.0`

## Allowed claims

- Under declared schema, integrity, catalog, and trust-root assumptions, the reward-binding decider establishes that a declared reward references this trace, these verifier profiles and results, this environment profile, and an authorized issuer.
- Existing trace-safety claims from 0.6.x remain unchanged.

## Forbidden claims

See `docs/pf-core/claim-boundary.md` (includes reward overclaim phrases).

## TCB additions (0.7.0)

| Artifact | Role |
|----------|------|
| `PFCore/RewardBinding.lean` | Model + predicates + `*D_sound` |
| `PFCore/RewardBindingCertificate.lean` | Certificate struct + soundness |
| `PFCore/RewardBindingReplay.lean` | Hand-encoded goldens |
| `reward_binding_*.schema.json` | Trusted JSON contracts |
| `pf_core/reward_binding.py` | Runtime decider |
| `pf_core/reward_binding_emit.py` | Emit / replay |

## Explicitly outside TCB

`adapters/pcs/` (mirrored PCS schemas, reward_binding_adapter, fixtures).

## Reconstruct (clean checkout)

```bash
git checkout pf-core-v0.7.0
cd pf-core/lean && lake build
export PYTHONPATH=pf-core/validator:.
python -m pf_core.cli core schema-check --schemas pf-core/schemas
python pf-core/scripts/validate_examples.py
python -m pf_core.cli core audit-boundary --root .
pytest adapters/pcs/tests pf-core/validator/tests -q
```

Windows without `lake`: run Python gates; defer Lean to CI.
