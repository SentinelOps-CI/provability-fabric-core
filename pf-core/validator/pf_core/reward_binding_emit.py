"""Emit and replay pf-core.reward_binding_certificate.v0."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from pf_core.errors import PFCoreError
from pf_core.hash_chain import canonical_json
from pf_core.reward_binding import (
    OUTCOME_SAFE,
    decide_reward_binding,
    evaluate_predicates,
)
from pf_core.schemas import load_registry, validate_object

CHECKER = "lean4"
CHECKER_VERSION = "4.14.0"
PROOF_REF = "pf-core/lean/PFCore/RewardBinding.lean"
DEFAULT_ASSUMPTIONS = [
    "A1",
    "A2",
    "A6",
    "A11",
    "A12",
    "A13",
    "A14",
]
PREDICATE_SET = [
    "RewardBoundToTrace",
    "VerifierConfigurationPinned",
    "EvidenceChainClosed",
    "RewardIssuerAuthorized",
]

FORBIDDEN_CERTIFICATE_PHRASES = [
    "this agent is safe",
    "this tool is secure",
    "this workflow is verified",
    "this model is aligned",
    "this runtime is formally verified",
    "verified agent",
    "safe reward",
    "verified objective",
    "reward proves correct objective",
]


def _reject_forbidden_text(obj: Mapping[str, Any]) -> None:
    blob = json.dumps(obj, sort_keys=True).lower()
    for phrase in FORBIDDEN_CERTIFICATE_PHRASES:
        if phrase in blob:
            raise PFCoreError(
                "ForbiddenCertificateClaim",
                f"certificate text must not contain forbidden phrase: {phrase!r}",
            )


def _integrity_digest(cert_without_envelope: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        canonical_json(cert_without_envelope).encode("utf-8")
    ).hexdigest()


def emit_reward_binding_certificate(
    binding_input: Mapping[str, Any],
    *,
    certificate_id: Optional[str] = None,
    source_commit: str = "unknown",
    assumptions: Optional[list] = None,
    claim_class: str = "Lean-proved",
) -> Dict[str, Any]:
    decision = decide_reward_binding(binding_input)
    if decision["outcome"] != OUTCOME_SAFE or not decision["binding_safe"]:
        raise PFCoreError(
            "RewardBindingNotSafe",
            "refusing to emit certificate unless outcome is safe "
            f"(got {decision['outcome']})",
        )

    base: Dict[str, Any] = {
        "schema_version": "pf-core.reward_binding_certificate.v0",
        "certificate_id": certificate_id or f"rbc-{uuid.uuid4().hex[:12]}",
        "trace_digest": binding_input["trace_digest"],
        "reward_evidence_digest": binding_input["reward_evidence_digest"],
        "environment_profile_digest": binding_input["environment_profile_digest"],
        "verifier_profile_digests": list(binding_input["verifier_profile_digests"]),
        "verification_result_digests": list(
            binding_input["verification_result_digests"]
        ),
        "issuer": dict(binding_input["issuer"]),
        "authority_ref": binding_input["authority"]["authority_ref"],
        "predicate_results": dict(decision["predicate_results"]),
        "binding_safe": True,
        "outcome": OUTCOME_SAFE,
        "reason_codes": list(decision["reason_codes"]),
        "failed_predicates": [],
        "assumptions": list(assumptions or DEFAULT_ASSUMPTIONS),
        "checker": CHECKER,
        "checker_version": CHECKER_VERSION,
        "proof_ref": PROOF_REF,
        "source_commit": source_commit,
        "predicate_set": list(PREDICATE_SET),
        "claim_class": claim_class,
        "created_by": "pf-core-validator",
    }
    digest = _integrity_digest(base)
    cert = dict(base)
    cert["integrity_envelope"] = {"alg": "sha256", "digest": digest}
    _reject_forbidden_text(cert)
    return cert


def replay_reward_binding_certificate(
    certificate: Mapping[str, Any],
    binding_input: Mapping[str, Any],
    *,
    schemas_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Independently re-run decider and verify integrity envelope / digests.

    `binding_input` must be the normalized trusted input (already resolved).
    Fails closed on tamper.
    """
    if schemas_dir is not None:
        registry = load_registry(schemas_dir)
        validate_object(certificate, registry)
        validate_object(binding_input, registry)

    if certificate.get("schema_version") != "pf-core.reward_binding_certificate.v0":
        raise PFCoreError(
            "IndeterminateUnsupportedVersion",
            "unsupported reward binding certificate schema",
        )

    envelope = certificate.get("integrity_envelope")
    if not isinstance(envelope, Mapping) or envelope.get("alg") != "sha256":
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            "certificate missing integrity envelope",
        )
    without = {k: v for k, v in certificate.items() if k != "integrity_envelope"}
    computed = _integrity_digest(without)
    if computed != envelope.get("digest"):
        raise PFCoreError(
            "RewardBindingReplayFailed",
            "certificate integrity envelope digest mismatch",
        )

    for field in (
        "trace_digest",
        "reward_evidence_digest",
        "environment_profile_digest",
    ):
        if certificate.get(field) != binding_input.get(field):
            raise PFCoreError(
                "RewardBindingReplayFailed",
                f"certificate/{field} does not match binding input",
            )

    if certificate.get("issuer") != binding_input.get("issuer"):
        raise PFCoreError(
            "RewardBindingReplayFailed",
            "certificate issuer does not match binding input",
        )
    if certificate.get("authority_ref") != binding_input.get("authority", {}).get(
        "authority_ref"
    ):
        raise PFCoreError(
            "RewardBindingReplayFailed",
            "certificate authority_ref does not match binding input",
        )

    decision = decide_reward_binding(binding_input)
    results = evaluate_predicates(binding_input)
    if results != certificate.get("predicate_results"):
        raise PFCoreError(
            "RewardBindingReplayFailed",
            "predicate_results mismatch on replay",
        )
    if decision["binding_safe"] != certificate.get("binding_safe"):
        raise PFCoreError(
            "RewardBindingReplayFailed",
            "binding_safe mismatch on replay",
        )
    if certificate.get("binding_safe") and decision["outcome"] != OUTCOME_SAFE:
        raise PFCoreError(
            "RewardBindingReplayFailed",
            "certificate claims binding_safe but decider disagrees",
        )
    return {
        "ok": True,
        "outcome": decision["outcome"],
        "binding_safe": decision["binding_safe"],
        "predicate_results": results,
    }
