"""Reward-binding predicates and multi-outcome decider (trusted runtime)."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence, Tuple

from pf_core.errors import PFCoreError

PREDICATE_IDS = (
    "RewardBoundToTrace",
    "VerifierConfigurationPinned",
    "EvidenceChainClosed",
    "RewardIssuerAuthorized",
)

OUTCOME_SAFE = "safe"
OUTCOME_UNSAFE = "unsafe"
OUTCOME_INVALID_INPUT = "indeterminate_invalid_input"
OUTCOME_MISSING_REFERENCE = "indeterminate_missing_reference"
OUTCOME_UNTRUSTED_ARTIFACT = "indeterminate_untrusted_artifact"
OUTCOME_UNSUPPORTED_VERSION = "indeterminate_unsupported_version"

INPUT_SCHEMA = "pf-core.reward_binding_input.v0"


def reward_bound_to_trace(inp: Mapping[str, Any]) -> bool:
    return inp.get("reward_trace_digest") == inp.get("trace_digest")


def verifier_configuration_pinned(inp: Mapping[str, Any]) -> bool:
    profiles = list(inp.get("verifier_profiles") or [])
    bindings = list(inp.get("verification_bindings") or [])
    result_digests = list(inp.get("verification_result_digests") or [])
    if not bindings or not profiles:
        return False
    profile_map: Dict[str, str] = {}
    for profile in profiles:
        pid = profile.get("profile_id")
        digest = profile.get("config_digest")
        if not isinstance(pid, str) or not isinstance(digest, str):
            return False
        if pid in profile_map and profile_map[pid] != digest:
            return False
        profile_map[pid] = digest
    covered: List[str] = []
    for binding in bindings:
        pid = binding.get("profile_id")
        digest = binding.get("config_digest")
        result = binding.get("result_digest")
        if not isinstance(pid, str) or not isinstance(digest, str):
            return False
        if profile_map.get(pid) != digest:
            return False
        if not isinstance(result, str):
            return False
        covered.append(result)
    # Match Lean mergeSort (· ≤ ·) on String digests.
    if sorted(covered) != sorted(result_digests):
        return False
    return True


def evidence_chain_closed(inp: Mapping[str, Any]) -> bool:
    closure = inp.get("artifact_closure")
    if not isinstance(closure, Mapping):
        return False
    if not closure.get("closed"):
        return False
    if not closure.get("integrity_ok"):
        return False
    if not closure.get("classes_ok"):
        return False
    refs = closure.get("refs")
    if not isinstance(refs, list) or not refs:
        return False
    return True


def _issuer_authorized_by_authority(
    issuer: Mapping[str, Any],
    authorized: Sequence[Mapping[str, Any]],
) -> bool:
    for entry in authorized:
        if (
            entry.get("principal_id") == issuer.get("principal_id")
            and entry.get("tenant_id") == issuer.get("tenant_id")
        ):
            return True
    return False


def reward_issuer_authorized(inp: Mapping[str, Any]) -> bool:
    authority = inp.get("authority")
    issuer = inp.get("issuer")
    lifecycle = inp.get("lifecycle")
    if not isinstance(authority, Mapping) or not isinstance(issuer, Mapping):
        return False
    if not isinstance(lifecycle, Mapping):
        return False
    if authority.get("revoked"):
        return False
    if lifecycle.get("stale"):
        return False
    issued_at = lifecycle.get("issued_at")
    valid_from = authority.get("valid_from")
    valid_until = authority.get("valid_until")
    if not isinstance(issued_at, int) or not isinstance(valid_from, int):
        return False
    if not isinstance(valid_until, int):
        return False
    if issued_at < valid_from or issued_at > valid_until:
        return False
    if authority.get("claim_class") != lifecycle.get("required_claim_class"):
        return False
    if authority.get("environment_digest") != inp.get("environment_profile_digest"):
        return False
    authorized = authority.get("authorized_issuers") or []
    if not isinstance(authorized, list):
        return False
    return _issuer_authorized_by_authority(issuer, authorized)


def evaluate_predicates(inp: Mapping[str, Any]) -> Dict[str, bool]:
    return {
        "RewardBoundToTrace": reward_bound_to_trace(inp),
        "VerifierConfigurationPinned": verifier_configuration_pinned(inp),
        "EvidenceChainClosed": evidence_chain_closed(inp),
        "RewardIssuerAuthorized": reward_issuer_authorized(inp),
    }


def reward_binding_safe(inp: Mapping[str, Any]) -> bool:
    results = evaluate_predicates(inp)
    return all(results.values())


def decide_reward_binding(inp: Mapping[str, Any]) -> Dict[str, Any]:
    """Multi-outcome decider. Fail closed; binding_safe only when outcome is safe."""
    if inp.get("schema_version") != INPUT_SCHEMA:
        return _decision(
            OUTCOME_UNSUPPORTED_VERSION,
            {},
            reason_codes=["unsupported_input_schema"],
            failed=[],
        )

    required = [
        "trace_digest",
        "reward_trace_digest",
        "reward_evidence_digest",
        "environment_profile_digest",
        "issuer",
        "authority",
        "lifecycle",
        "artifact_closure",
        "verifier_profiles",
        "verification_bindings",
        "verification_result_digests",
    ]
    for field in required:
        if field not in inp:
            return _decision(
                OUTCOME_INVALID_INPUT,
                {},
                reason_codes=[f"missing_field:{field}"],
                failed=list(PREDICATE_IDS),
            )

    closure = inp.get("artifact_closure")
    if isinstance(closure, Mapping):
        if closure.get("integrity_ok") is False:
            results = evaluate_predicates(inp)
            return _decision(
                OUTCOME_UNTRUSTED_ARTIFACT,
                results,
                reason_codes=["artifact_integrity_failed"],
                failed=[p for p, ok in results.items() if not ok] or ["EvidenceChainClosed"],
            )
        if closure.get("closed") is False or not closure.get("refs"):
            results = evaluate_predicates(inp)
            return _decision(
                OUTCOME_MISSING_REFERENCE,
                results,
                reason_codes=["artifact_closure_incomplete"],
                failed=[p for p, ok in results.items() if not ok] or ["EvidenceChainClosed"],
            )

    results = evaluate_predicates(inp)
    failed = [pid for pid, ok in results.items() if not ok]
    if not failed:
        return _decision(OUTCOME_SAFE, results, reason_codes=[], failed=[])
    reasons = [f"predicate_failed:{pid}" for pid in failed]
    return _decision(OUTCOME_UNSAFE, results, reason_codes=reasons, failed=failed)


def _decision(
    outcome: str,
    results: Mapping[str, bool],
    *,
    reason_codes: List[str],
    failed: List[str],
) -> Dict[str, Any]:
    predicate_results = {
        pid: bool(results.get(pid, False)) for pid in PREDICATE_IDS
    }
    return {
        "schema_version": "pf-core.reward_binding_decision.v0",
        "outcome": outcome,
        "binding_safe": outcome == OUTCOME_SAFE,
        "reason_codes": list(reason_codes),
        "failed_predicates": list(failed),
        "predicate_results": predicate_results,
    }


def assert_reward_binding_safe(inp: Mapping[str, Any]) -> Dict[str, Any]:
    decision = decide_reward_binding(inp)
    if not decision["binding_safe"]:
        raise PFCoreError(
            "RewardBindingNotSafe",
            f"reward binding outcome={decision['outcome']} "
            f"failed={decision['failed_predicates']}",
        )
    return decision


# Truth-table helpers used by tests (positive / negative cases from the work order).

def truth_table_cases() -> List[Tuple[str, Dict[str, Any], bool]]:
    """Return (name, mutated_field_path_hint, expect_predicate_true) fixtures builder keys."""
    return [
        ("bound_trace_ok", {}, True),
        ("bound_trace_mismatch", {"reward_trace_digest": "diff"}, False),
        ("verifier_pin_ok", {}, True),
        ("verifier_pin_conflict", {"profile_conflict": True}, False),
        ("evidence_closed_ok", {}, True),
        ("evidence_open", {"artifact_closure": {"closed": False}}, False),
        ("issuer_ok", {}, True),
        ("issuer_revoked", {"authority": {"revoked": True}}, False),
    ]
