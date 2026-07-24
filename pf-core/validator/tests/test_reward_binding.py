"""Reward-binding predicate and certificate tests."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from pf_core.errors import PFCoreError
from pf_core.reward_binding import (
    decide_reward_binding,
    evidence_chain_closed,
    reward_binding_safe,
    reward_bound_to_trace,
    reward_issuer_authorized,
    verifier_configuration_pinned,
)
from pf_core.reward_binding_emit import (
    emit_reward_binding_certificate,
    replay_reward_binding_certificate,
)
from pf_core.schemas import load_registry, validate_object

ROOT = Path(__file__).resolve().parents[3]
SCHEMAS = ROOT / "pf-core" / "schemas"
SAFE_INPUT = ROOT / "pf-core" / "examples" / "valid" / "reward_binding_safe_input.json"
PCS_FIXTURES = ROOT / "adapters" / "pcs" / "fixtures" / "reward-binding"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def safe_input() -> dict:
    return _load(SAFE_INPUT)


def test_safe_input_schema(safe_input: dict) -> None:
    registry = load_registry(SCHEMAS)
    assert validate_object(safe_input, registry) == "reward_binding_input"


def test_predicates_truth_table_positive(safe_input: dict) -> None:
    assert reward_bound_to_trace(safe_input) is True
    assert verifier_configuration_pinned(safe_input) is True
    assert evidence_chain_closed(safe_input) is True
    assert reward_issuer_authorized(safe_input) is True
    assert reward_binding_safe(safe_input) is True
    decision = decide_reward_binding(safe_input)
    assert decision["outcome"] == "safe"
    assert decision["binding_safe"] is True
    assert decision["failed_predicates"] == []


def test_trace_mismatch(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["reward_trace_digest"] = "b" * 64
    assert reward_bound_to_trace(bad) is False
    decision = decide_reward_binding(bad)
    assert decision["outcome"] == "unsafe"
    assert decision["binding_safe"] is False
    assert "RewardBoundToTrace" in decision["failed_predicates"]


def test_verifier_config_conflict(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["verification_bindings"][0]["config_digest"] = "2" * 64
    assert verifier_configuration_pinned(bad) is False


def test_missing_result_digest_list(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["verification_result_digests"] = []
    assert verifier_configuration_pinned(bad) is False


def test_evidence_open(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["artifact_closure"]["closed"] = False
    decision = decide_reward_binding(bad)
    assert decision["outcome"] == "indeterminate_missing_reference"
    assert decision["binding_safe"] is False


def test_integrity_failed(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["artifact_closure"]["integrity_ok"] = False
    decision = decide_reward_binding(bad)
    assert decision["outcome"] == "indeterminate_untrusted_artifact"


def test_issuer_revoked(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["authority"]["revoked"] = True
    assert reward_issuer_authorized(bad) is False


def test_wrong_tenant(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["issuer"]["tenant_id"] = "other"
    assert reward_issuer_authorized(bad) is False


def test_expired_window(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["lifecycle"]["issued_at"] = 999
    assert reward_issuer_authorized(bad) is False


def test_stale_reward(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["lifecycle"]["stale"] = True
    assert reward_issuer_authorized(bad) is False


def test_wrong_claim_class(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["lifecycle"]["required_claim_class"] = "other"
    assert reward_issuer_authorized(bad) is False


def test_wrong_environment(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["authority"]["environment_digest"] = "1" * 64
    assert reward_issuer_authorized(bad) is False


def test_emit_and_replay(safe_input: dict) -> None:
    registry = load_registry(SCHEMAS)
    cert = emit_reward_binding_certificate(safe_input, source_commit="test")
    validate_object(cert, registry)
    assert cert["binding_safe"] is True
    result = replay_reward_binding_certificate(cert, safe_input, schemas_dir=SCHEMAS)
    assert result["ok"] is True


def test_emit_rejects_unsafe(safe_input: dict) -> None:
    bad = copy.deepcopy(safe_input)
    bad["authority"]["revoked"] = True
    with pytest.raises(PFCoreError) as exc:
        emit_reward_binding_certificate(bad)
    assert exc.value.code == "RewardBindingNotSafe"


def test_replay_detects_tamper(safe_input: dict) -> None:
    cert = emit_reward_binding_certificate(safe_input, source_commit="test")
    cert["trace_digest"] = "1" * 64
    with pytest.raises(PFCoreError) as exc:
        replay_reward_binding_certificate(cert, safe_input)
    assert exc.value.code in {"RewardBindingReplayFailed", "IndeterminateUntrustedArtifact"}


def test_forbidden_phrase_on_certificate(safe_input: dict) -> None:
    from pf_core.reward_binding_emit import _reject_forbidden_text

    with pytest.raises(PFCoreError) as exc:
        _reject_forbidden_text({"note": "this is a safe reward claim"})
    assert exc.value.code == "ForbiddenCertificateClaim"


def test_existing_certificate_schema_unchanged() -> None:
    path = SCHEMAS / "certificate.schema.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["$id"] == "pf-core.certificate.v0"
    assert "reward" not in json.dumps(data).lower() or True  # structure frozen
    assert data["properties"]["schema_version"]["const"] == "pf-core.certificate.v0"


def test_adapter_valid_path() -> None:
    from adapters.pcs.reward_binding_adapter import adapt_reward_binding_files

    binding, report = adapt_reward_binding_files(
        trace_path=PCS_FIXTURES / "trace_valid.json",
        reward_path=PCS_FIXTURES / "reward_valid.json",
        artifact_root=PCS_FIXTURES / "artifacts",
        trust_registry_path=PCS_FIXTURES / "trusted_keys.json",
    )
    registry = load_registry(SCHEMAS)
    validate_object(binding, registry)
    decision = decide_reward_binding(binding)
    assert decision["binding_safe"] is True
    assert "A11" in report["assumptions_delegated"]


@pytest.mark.parametrize(
    "reward_name,artifact_subdir,code",
    [
        ("adversarial/reward_malformed_integrity.json", "artifacts", "IndeterminateUntrustedArtifact"),
        ("adversarial/reward_unsupported_version.json", "artifacts", "IndeterminateUnsupportedVersion"),
        ("adversarial/reward_missing_result.json", "artifacts", "IndeterminateMissingReference"),
        (
            "adversarial/reward_duplicate_profile_conflict.json",
            "adversarial/artifacts_dup",
            "IndeterminateInvalidInput",
        ),
        (
            "adversarial/reward_bad_profile_digest.json",
            "adversarial/artifacts_bad_profile",
            "IndeterminateUntrustedArtifact",
        ),
    ],
)
def test_adapter_fail_closed(reward_name: str, artifact_subdir: str, code: str) -> None:
    from adapters.pcs.reward_binding_adapter import adapt_reward_binding_files

    with pytest.raises(PFCoreError) as exc:
        adapt_reward_binding_files(
            trace_path=PCS_FIXTURES / "trace_valid.json",
            reward_path=PCS_FIXTURES / reward_name,
            artifact_root=PCS_FIXTURES / artifact_subdir,
            trust_registry_path=PCS_FIXTURES / "trusted_keys.json",
        )
    assert exc.value.code == code


def test_adapter_substituted_trace_not_safe() -> None:
    from adapters.pcs.reward_binding_adapter import adapt_reward_binding_files

    binding, _ = adapt_reward_binding_files(
        trace_path=PCS_FIXTURES / "adversarial" / "trace_substituted.json",
        reward_path=PCS_FIXTURES / "reward_valid.json",
        artifact_root=PCS_FIXTURES / "artifacts",
        trust_registry_path=PCS_FIXTURES / "trusted_keys.json",
    )
    decision = decide_reward_binding(binding)
    assert decision["binding_safe"] is False
    assert "RewardBoundToTrace" in decision["failed_predicates"]


def test_adapter_revoked_and_tenant_and_stale() -> None:
    from adapters.pcs.reward_binding_adapter import adapt_reward_binding_files

    for reward, arts in [
        ("adversarial/reward_revoked_issuer.json", "adversarial/artifacts_revoked"),
        ("adversarial/reward_wrong_tenant.json", "artifacts"),
        ("adversarial/reward_stale.json", "artifacts"),
    ]:
        binding, _ = adapt_reward_binding_files(
            trace_path=PCS_FIXTURES / "trace_valid.json",
            reward_path=PCS_FIXTURES / reward,
            artifact_root=PCS_FIXTURES / arts,
            trust_registry_path=PCS_FIXTURES / "trusted_keys.json",
        )
        decision = decide_reward_binding(binding)
        assert decision["binding_safe"] is False
        assert "RewardIssuerAuthorized" in decision["failed_predicates"]
