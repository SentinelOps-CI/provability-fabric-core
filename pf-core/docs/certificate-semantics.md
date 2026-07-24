# PF-Core Certificate Semantics

## Soundness split

- **Lean proves:** `certificate_safe_sound` — `safe` bit matches `TraceSafe`
- **Runtime validates:** schema, hash chain, decider replay
- **Assumptions:** A1 (schema), A2 (hash chain), A6 (deterministic compile)

## Structure

Certificates follow `pf-core.certificate.v0`:

| Field | Meaning |
|-------|---------|
| `certificate_id` | Unique certificate identifier |
| `trace_hash` | SHA-256 of canonical trace payload (excluding `trace_hash`) |
| `contract_hash` | SHA-256 of canonical contract JSON |
| `proof_ref` | Lean proof artifact path |
| `checker` / `checker_version` | Checker identity (e.g. `lean4`) |
| `claim_class` | T1–T5 classification label |
| `assumptions` | Assumption IDs (e.g. `A1`, `A2`) |
| `event_count` | Number of events in trace |
| `safe` | Result of `trace_safe` decider |

## Hash chain (events)

1. Genesis `previous_event_hash`: 64 ASCII `0` characters.
2. Canonical payload: event object with `event_hash` field removed, JSON serialized with sorted keys and minimal separators (PCS-style).
3. `event_hash = sha256(payload)` as lowercase hex.
4. `previous_event_hash` of event *n* must equal `event_hash` of event *n-1*.
5. `trace_hash = sha256(canonical_json(trace \\ {trace_hash}))`.

## Emission

```bash
pf core emit-certificate \
  --trace pf-core/examples/valid/file_read_allowed_trace.json \
  --contract pf-core/schemas/contract.schema.json

pf core emit-artifacts \
  --file pf-core/examples/valid/mcp_sidecar_observation.json \
  --out-dir /tmp/pf-core-artifacts
```

## Lean replay scope

`pf core check-trace --lean-check` builds `PFCore.Replay` against **three release golden traces** only (`file_read_allowed_trace.json`, `handoff_trace.json`, `pcs_replay_trace.json`). This is an intentional performance gate: Python deciders validate all traces; Lean replay confirms decider soundness on pinned goldens without deserializing arbitrary trace JSON in Lean.

## JSON certificate metadata superset

Wire certificates (`pf-core.certificate.v0`) include `schema_version`, `checker_version`, and organizational fields (`created_by`) that are not modeled in the Lean `Certificate` struct. Lean proves the `safe` bit against `TraceSafe`; JSON fields are runtime metadata documented here and in `runtime-mapping.md`.

## Trusted claims (T1 + T4)

- If `safe` is true and deciders match Lean, every allowed event has `ActionAllowed` action.
- Hash chain validity is T4 (validator), not Lean-proved.

## Non-claims

- Certificate does not prove external execution or PCS bundle validity.
- Certificate does not prove OS enforcement of denials.

## Reward-binding certificates (`pf-core.reward_binding_certificate.v0`)

Independent of `pf-core.certificate.v0` (frozen). Fields bind digests, issuer, authority ref, per-predicate results, `binding_safe`, assumptions (incl. A11–A14), checker pins, proof ref, source commit, and integrity envelope. Only outcome `safe` may set `binding_safe: true`.

```bash
pf core emit-reward-binding-certificate \
  --input pf-core/examples/valid/reward_binding_safe_input.json \
  --out /tmp/reward_binding_certificate.json

pf core replay-reward-binding \
  --certificate /tmp/reward_binding_certificate.json \
  --input pf-core/examples/valid/reward_binding_safe_input.json
```

Lean proves `reward_binding_certificate_safe_sound`. Replay re-runs the decider and checks the integrity envelope (fail closed on tamper).

Forbidden certificate text (emitters): "This agent is safe", "This tool is secure", "This workflow is verified", plus reward overclaim phrases listed in `reward_binding_emit.py`.
