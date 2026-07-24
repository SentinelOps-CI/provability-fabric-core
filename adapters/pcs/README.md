# PCS adapters (untrusted)

This tree is **outside the PF-Core TCB**. It normalizes portable PCS-shaped evidence into trusted PF-Core schemas. Predicate acceptance truth lives only in `pf_core/reward_binding.py` and Lean `PFCore.RewardBinding`.

## Mirrored schemas

Immutable mirrors under `adapters/pcs/schemas/`:

| Schema `$id` | File |
|--------------|------|
| `pcs.reward_evidence_envelope.v0` | `reward_evidence_envelope.schema.json` |
| `pcs.verifier_profile.v0` | `verifier_profile.schema.json` |
| `pcs.environment_profile.v0` | `environment_profile.schema.json` |
| `pcs.verification_result.v0` | `verification_result.schema.json` |
| `pcs.authority_record.v0` | `authority_record.schema.json` |

Upstream to pcs-core via companion tickets in `docs/pf-core/pf-va-pr-artifacts/`. Do not invent a second portable evidence standard under `pf-core/schemas/`.

### Schema pin digests (SHA-256 of canonical file bytes)

Regenerate with:

```bash
python -c "import hashlib,pathlib; p=pathlib.Path('adapters/pcs/schemas');
[print(f.name, hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(p.glob('*.schema.json'))]"
```

Pins are recorded in `adapters/pcs/schemas/SCHEMA_PINS.json` after VA-01 land.

## Trust registry (`trusted_keys.json`)

Operator pin format:

```json
{
  "schema_version": "pcs.trusted_keys.v0",
  "keys": [
    { "key_id": "org-root-1", "alg": "sha256", "public_pin": "<hex64>" }
  ]
}
```

`reward_binding_adapter` accepts an integrity envelope only when `key_id` is listed and the recomputed payload digest matches `integrity.digest`. Trust-root correctness is assumption A13 (organizational).

## Reward-binding adapter

```bash
python -m adapters.pcs.reward_binding_adapter \
  --trace trace.json \
  --reward-evidence reward.json \
  --artifact-root artifacts/ \
  --trust-registry trusted_keys.json
```

Emits `RewardBindingInput` (`pf-core.reward_binding_input.v0`) plus a mapping report listing discharged vs delegated assumptions. Never sets predicate acceptance.

## Non-claims

Adapter success does not imply reward correctness, verifier accuracy, environment fidelity, or RL/judge objective endorsement.
