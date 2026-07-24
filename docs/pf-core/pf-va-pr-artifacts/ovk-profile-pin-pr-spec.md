# PF-VA PR Spec — OVK: pin verifier profile

- Repo: OVK (sibling)
- Pin: `adapters/pcs/fixtures/ovk-verifier-profile/verifier_profile.json`
- PF-Core tag: `pf-core-v0.7.0`

## Goal

OVK documents / CI pins the `ovk-basic-v0` verifier profile config digest so reward-binding `VerifierConfigurationPinned` can reference an immutable profile. Checker invocation remains future work; this PR only pins the profile artifact.

## Acceptance

```bash
# Profile JSON validates against mirrored pcs.verifier_profile.v0
python -c "import json; json.load(open('adapters/pcs/fixtures/ovk-verifier-profile/verifier_profile.json'))"
```

## Non-claims

Profile pin does not prove verifier accuracy or false-acceptance metrics.
