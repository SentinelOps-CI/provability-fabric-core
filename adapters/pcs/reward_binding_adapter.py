"""Untrusted PCS → RewardBindingInput adapter (outside PF-Core TCB)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from pf_core.errors import PFCoreError
from pf_core.hash_chain import canonical_json, normalize_hash

SUPPORTED_ENVELOPE_VERSION = "pcs.reward_evidence_envelope.v0"
SUPPORTED_PROFILE_VERSION = "pcs.verifier_profile.v0"
SUPPORTED_ENV_VERSION = "pcs.environment_profile.v0"
SUPPORTED_RESULT_VERSION = "pcs.verification_result.v0"
SUPPORTED_AUTHORITY_VERSION = "pcs.authority_record.v0"

ARTIFACT_CLASS_VERIFIER_PROFILE = "verifier_profile"
ARTIFACT_CLASS_ENVIRONMENT_PROFILE = "environment_profile"
ARTIFACT_CLASS_VERIFICATION_RESULT = "verification_result"
ARTIFACT_CLASS_AUTHORITY_RECORD = "authority_record"

EXPECTED_CLASS = {
    ARTIFACT_CLASS_VERIFIER_PROFILE: SUPPORTED_PROFILE_VERSION,
    ARTIFACT_CLASS_ENVIRONMENT_PROFILE: SUPPORTED_ENV_VERSION,
    ARTIFACT_CLASS_VERIFICATION_RESULT: SUPPORTED_RESULT_VERSION,
    ARTIFACT_CLASS_AUTHORITY_RECORD: SUPPORTED_AUTHORITY_VERSION,
}


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_obj(obj: Mapping[str, Any]) -> str:
    return _sha256_bytes(canonical_json(obj).encode("utf-8"))


def _payload_without_integrity(obj: Mapping[str, Any]) -> Dict[str, Any]:
    payload = dict(obj)
    payload.pop("integrity", None)
    return payload


def load_pcs_registry(schemas_dir: Path) -> Registry:
    resources: Dict[str, Resource] = {}
    for path in sorted(schemas_dir.glob("*.schema.json")):
        contents = json.loads(path.read_text(encoding="utf-8"))
        schema_id = contents.get("$id", path.name)
        resources[schema_id] = Resource.from_contents(contents)
    return Registry().with_resources(resources.items())


def validate_pcs_object(obj: Mapping[str, Any], registry: Registry) -> str:
    version = obj.get("schema_version")
    if not isinstance(version, str):
        raise PFCoreError(
            "IndeterminateUnsupportedVersion",
            "PCS object missing schema_version",
            "schema_version",
        )
    resource = registry.get(version)
    if resource is None:
        raise PFCoreError(
            "IndeterminateUnsupportedVersion",
            f"unsupported PCS schema_version: {version}",
            "schema_version",
        )
    validator = Draft202012Validator(resource.contents, registry=registry)
    errors = sorted(validator.iter_errors(obj), key=lambda e: e.path)
    if errors:
        err = errors[0]
        path = "/".join(str(p) for p in err.path)
        raise PFCoreError("IndeterminateInvalidInput", err.message, path or None)
    return version


def load_trust_registry(path: Path) -> Dict[str, str]:
    data = _load_json(path)
    keys = data.get("keys")
    if not isinstance(keys, list):
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            "trusted_keys.json missing keys[]",
            "keys",
        )
    out: Dict[str, str] = {}
    for entry in keys:
        if not isinstance(entry, Mapping):
            continue
        key_id = entry.get("key_id")
        pin = entry.get("public_pin")
        if isinstance(key_id, str) and isinstance(pin, str):
            out[key_id] = normalize_hash(pin) if len(pin) > 10 else pin
    if not out:
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            "trusted_keys.json has no usable keys",
            "keys",
        )
    return out


def verify_integrity_envelope(
    obj: Mapping[str, Any],
    trusted_keys: Mapping[str, str],
) -> str:
    integrity = obj.get("integrity")
    if not isinstance(integrity, Mapping):
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            "missing integrity envelope",
            "integrity",
        )
    if integrity.get("alg") != "sha256":
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            "unsupported integrity alg",
            "integrity/alg",
        )
    key_id = integrity.get("key_id")
    if not isinstance(key_id, str) or key_id not in trusted_keys:
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            f"integrity key_id not in trust registry: {key_id!r}",
            "integrity/key_id",
        )
    try:
        claimed = normalize_hash(str(integrity.get("digest", "")))
    except PFCoreError as exc:
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            f"malformed integrity digest: {exc.message}",
            "integrity/digest",
        ) from exc
    computed = _sha256_obj(_payload_without_integrity(obj))
    if claimed != computed:
        raise PFCoreError(
            "IndeterminateUntrustedArtifact",
            "integrity digest mismatch",
            "integrity/digest",
        )
    return computed


def _resolve_artifact(
    artifact_root: Path,
    artifact_id: str,
    expected_digest: str,
    expected_class: str,
    seen: Dict[str, str],
) -> Dict[str, Any]:
    if artifact_id in seen and seen[artifact_id] != expected_digest:
        raise PFCoreError(
            "IndeterminateInvalidInput",
            f"ambiguous artifact id {artifact_id!r} with conflicting digests",
            artifact_id,
        )
    path = artifact_root / f"{artifact_id}.json"
    if not path.exists():
        raise PFCoreError(
            "IndeterminateMissingReference",
            f"artifact not found: {artifact_id}",
            artifact_id,
        )
    raw = path.read_bytes()
    obj = json.loads(raw.decode("utf-8"))
    if not isinstance(obj, dict):
        raise PFCoreError(
            "IndeterminateInvalidInput",
            f"artifact {artifact_id} is not an object",
            artifact_id,
        )
    digest = _sha256_bytes(raw)
    try:
        want = normalize_hash(expected_digest)
    except PFCoreError as exc:
        raise PFCoreError(
            "IndeterminateInvalidInput",
            f"malformed artifact digest for {artifact_id}: {exc.message}",
            artifact_id,
        ) from exc
    if digest != want:
        # Also allow digest of canonical JSON payload (fixtures may store pretty JSON).
        digest_canon = _sha256_obj(obj)
        if digest_canon != want:
            raise PFCoreError(
                "IndeterminateUntrustedArtifact",
                f"artifact digest mismatch for {artifact_id}",
                artifact_id,
            )
        digest = digest_canon
    seen[artifact_id] = digest
    version = obj.get("schema_version")
    expected_version = EXPECTED_CLASS.get(expected_class)
    if expected_version and version != expected_version:
        raise PFCoreError(
            "IndeterminateInvalidInput",
            f"artifact {artifact_id} wrong class/version: got {version}, "
            f"expected {expected_version}",
            artifact_id,
        )
    return obj


def _normalize_digest(value: str, path: str) -> str:
    try:
        return normalize_hash(value)
    except PFCoreError as exc:
        raise PFCoreError(
            "IndeterminateInvalidInput",
            f"malformed digest at {path}: {exc.message}",
            path,
        ) from exc


def adapt_reward_binding(
    *,
    trace: Mapping[str, Any],
    reward_evidence: Mapping[str, Any],
    artifact_root: Path,
    trust_registry_path: Path,
    pcs_schemas_dir: Optional[Path] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Validate PCS reward evidence and emit RewardBindingInput + mapping report.

    Fail-closed: raises PFCoreError with Indeterminate* codes; never returns safe.
    """
    schemas_dir = pcs_schemas_dir or Path(__file__).resolve().parent / "schemas"
    registry = load_pcs_registry(schemas_dir)
    trusted_keys = load_trust_registry(trust_registry_path)

    version = reward_evidence.get("schema_version")
    if version != SUPPORTED_ENVELOPE_VERSION:
        raise PFCoreError(
            "IndeterminateUnsupportedVersion",
            f"unsupported reward envelope version: {version}",
            "schema_version",
        )

    validate_pcs_object(reward_evidence, registry)
    envelope_digest = verify_integrity_envelope(reward_evidence, trusted_keys)

    trace_digest_raw = trace.get("trace_hash") or trace.get("trace_digest")
    if not isinstance(trace_digest_raw, str):
        raise PFCoreError(
            "IndeterminateInvalidInput",
            "trace missing trace_hash/trace_digest",
            "trace",
        )
    pf_trace_digest = _normalize_digest(trace_digest_raw, "trace/trace_hash")
    reward_trace_digest = _normalize_digest(
        str(reward_evidence["trace_digest"]), "reward/trace_digest"
    )

    seen: Dict[str, str] = {}
    refs: List[Dict[str, str]] = []
    closed = True
    integrity_ok = True
    classes_ok = True

    env_ref = reward_evidence["environment_profile_ref"]
    env_obj = _resolve_artifact(
        artifact_root,
        env_ref["id"],
        env_ref["digest"],
        ARTIFACT_CLASS_ENVIRONMENT_PROFILE,
        seen,
    )
    validate_pcs_object(env_obj, registry)
    env_digest = _normalize_digest(str(env_obj["digest"]), "environment/digest")
    refs.append(
        {
            "id": env_ref["id"],
            "class": ARTIFACT_CLASS_ENVIRONMENT_PROFILE,
            "digest": seen[env_ref["id"]],
        }
    )

    auth_ref = reward_evidence["authority_ref"]
    auth_obj = _resolve_artifact(
        artifact_root,
        auth_ref["id"],
        auth_ref["digest"],
        ARTIFACT_CLASS_AUTHORITY_RECORD,
        seen,
    )
    validate_pcs_object(auth_obj, registry)
    refs.append(
        {
            "id": auth_ref["id"],
            "class": ARTIFACT_CLASS_AUTHORITY_RECORD,
            "digest": seen[auth_ref["id"]],
        }
    )

    verification_bindings: List[Dict[str, str]] = []
    verification_result_digests: List[str] = []
    verifier_profiles: List[Dict[str, str]] = []
    verifier_profile_digests: List[str] = []
    profile_by_id: Dict[str, str] = {}

    for result_ref in reward_evidence["verifier_result_refs"]:
        result_obj = _resolve_artifact(
            artifact_root,
            result_ref["id"],
            result_ref["digest"],
            ARTIFACT_CLASS_VERIFICATION_RESULT,
            seen,
        )
        validate_pcs_object(result_obj, registry)
        result_digest = seen[result_ref["id"]]
        verification_result_digests.append(result_digest)
        refs.append(
            {
                "id": result_ref["id"],
                "class": ARTIFACT_CLASS_VERIFICATION_RESULT,
                "digest": result_digest,
            }
        )
        pref = result_obj["verifier_profile_ref"]
        profile_obj = _resolve_artifact(
            artifact_root,
            pref["id"],
            pref["digest"],
            ARTIFACT_CLASS_VERIFIER_PROFILE,
            seen,
        )
        validate_pcs_object(profile_obj, registry)
        if profile_obj.get("status") in {"revoked", "superseded"}:
            # Still normalize; trusted issuer/profile predicates decide acceptance.
            pass
        config_digest = _normalize_digest(
            str(profile_obj["config_digest"]), f"profile/{pref['id']}/config_digest"
        )
        profile_id = str(profile_obj["profile_id"])
        if profile_id in profile_by_id and profile_by_id[profile_id] != config_digest:
            raise PFCoreError(
                "IndeterminateInvalidInput",
                f"duplicate profile id {profile_id!r} with conflicting config digest",
                profile_id,
            )
        if profile_id not in profile_by_id:
            profile_by_id[profile_id] = config_digest
            verifier_profiles.append(
                {"profile_id": profile_id, "config_digest": config_digest}
            )
            verifier_profile_digests.append(config_digest)
            refs.append(
                {
                    "id": pref["id"],
                    "class": ARTIFACT_CLASS_VERIFIER_PROFILE,
                    "digest": seen[pref["id"]],
                }
            )
        verification_bindings.append(
            {
                "result_digest": result_digest,
                "profile_id": profile_id,
                "config_digest": config_digest,
            }
        )

    issuer = {
        "principal_id": str(reward_evidence["issuer"]["principal_id"]),
        "tenant_id": str(reward_evidence["issuer"]["tenant_id"]),
    }
    auth_env = _normalize_digest(
        str(auth_obj["environment_digest"]), "authority/environment_digest"
    )
    authority = {
        "authority_ref": str(auth_obj["authority_id"]),
        "digest": seen[auth_ref["id"]],
        "valid_from": int(auth_obj["valid_from"]),
        "valid_until": int(auth_obj["valid_until"]),
        "revoked": bool(auth_obj["revoked"]),
        "claim_class": str(auth_obj["claim_class"]),
        "environment_digest": auth_env,
        "authorized_issuers": [
            {
                "principal_id": str(i["principal_id"]),
                "tenant_id": str(i["tenant_id"]),
            }
            for i in auth_obj["authorized_issuers"]
        ],
    }
    claim_class = str(
        reward_evidence.get("claim_class") or auth_obj["claim_class"]
    )
    lifecycle = {
        "issued_at": int(reward_evidence["issued_at"]),
        "stale": bool(reward_evidence.get("stale", False)),
        "required_claim_class": claim_class,
    }

    binding_input: Dict[str, Any] = {
        "schema_version": "pf-core.reward_binding_input.v0",
        "trace_digest": pf_trace_digest,
        "reward_trace_digest": reward_trace_digest,
        "reward_evidence_digest": envelope_digest,
        "environment_profile_digest": env_digest,
        "verifier_profile_digests": verifier_profile_digests,
        "verification_result_digests": verification_result_digests,
        "verifier_profiles": verifier_profiles,
        "verification_bindings": verification_bindings,
        "issuer": issuer,
        "authority": authority,
        "lifecycle": lifecycle,
        "artifact_closure": {
            "closed": closed,
            "integrity_ok": integrity_ok,
            "classes_ok": classes_ok,
            "refs": refs,
        },
    }

    mapping_report = {
        "adapter": "pcs.reward_binding_adapter",
        "envelope_id": reward_evidence.get("envelope_id"),
        "assumptions_discharged": [
            "A1-schema-validate-pcs-mirrors",
            "integrity-envelope-checked",
            "artifact-refs-resolved",
            "digests-normalized-hex64",
        ],
        "assumptions_delegated": ["A11", "A12", "A13", "A14"],
        "field_map": {
            "trace.trace_hash": "trace_digest",
            "reward.trace_digest": "reward_trace_digest",
            "reward.integrity.digest": "reward_evidence_digest",
            "environment.digest": "environment_profile_digest",
            "authority.*": "authority.*",
            "results+profiles": "verification_bindings / verifier_profiles",
        },
        "artifact_ids": sorted(seen.keys()),
    }
    return binding_input, mapping_report


def adapt_reward_binding_files(
    *,
    trace_path: Path,
    reward_path: Path,
    artifact_root: Path,
    trust_registry_path: Path,
    pcs_schemas_dir: Optional[Path] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    return adapt_reward_binding(
        trace=_load_json(trace_path),
        reward_evidence=_load_json(reward_path),
        artifact_root=artifact_root,
        trust_registry_path=trust_registry_path,
        pcs_schemas_dir=pcs_schemas_dir,
    )
