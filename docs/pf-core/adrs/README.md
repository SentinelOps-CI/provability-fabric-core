# PF-Core Architecture Decision Records

ADRs record irreversible or high-cost design choices for the trusted kernel and its adapters.

## Convention

| Field | Rule |
|-------|------|
| Location | `docs/pf-core/adrs/` |
| Naming | `NNN-short-kebab-title.md` (zero-padded) |
| Status | `Proposed` → `Accepted` → `Superseded` / `Deprecated` |
| Scope | One principal decision per ADR |
| Claims | Must respect `claim-boundary.md`; list non-claims explicitly |

## Template

```markdown
# ADR-NNN: Title

- Status: Accepted
- Date: YYYY-MM-DD
- Baseline: <git SHA>, Lean 4.14.0, Python 3.12+

## Context
## Decision
## Consequences
## Non-claims
## Rollback
```

## Index

| ADR | Title | Status |
|-----|-------|--------|
| [001](001-reward-binding-ownership.md) | Reward-binding ownership | Accepted |
