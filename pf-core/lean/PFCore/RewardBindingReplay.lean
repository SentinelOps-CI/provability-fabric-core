import PFCore.RewardBinding

/-!
# PFCore.RewardBindingReplay

Hand-encoded golden vectors (no JSON I/O). Must agree with Python fixtures
`pf-core/examples/valid/reward_binding_safe_input.json`.
-/

namespace PFCore

private def d0 : Hash :=
  "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
private def d1 : Hash :=
  "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
private def d2 : Hash :=
  "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
private def d3 : Hash :=
  "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
private def d4 : Hash :=
  "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"

private def goldenIssuer : Issuer :=
  { principalId := "issuer-1", tenantId := "tenant-lab" }

private def goldenAuthority : AuthorityRef :=
  { authorityId := "auth-1"
    digest := d4
    validFrom := 100
    validUntil := 200
    revoked := false
    claimClass := "reward_binding"
    environmentDigest := d2
    authorizedIssuers := [goldenIssuer] }

private def goldenProfiles : List VerifierRef :=
  [{ profileId := "vp-1", configDigest := d3 }]

private def goldenBindings : List VerificationBinding :=
  [{ resultDigest := d1, profileId := "vp-1", configDigest := d3 }]

private def goldenClosure : ArtifactClosure :=
  { closed := true
    integrityOk := true
    classesOk := true
    refs := [{ id := "env-1", className := "environment_profile", digest := d2 }] }

def goldenRewardBindingSafe : RewardBindingInput :=
  { traceDigest := d0
    rewardTraceDigest := d0
    rewardEvidenceDigest := d4
    environmentProfileDigest := d2
    verifierProfileDigests := [d3]
    verificationResultDigests := [d1]
    verifierProfiles := goldenProfiles
    verificationBindings := goldenBindings
    issuer := goldenIssuer
    authority := goldenAuthority
    lifecycle := { issuedAt := 150, stale := false, requiredClaimClass := "reward_binding" }
    artifactClosure := goldenClosure }

def goldenRewardBindingTraceMismatch : RewardBindingInput :=
  { goldenRewardBindingSafe with rewardTraceDigest := d1 }

example : rewardBindingSafeD goldenRewardBindingSafe = true := by native_decide
example : RewardBindingSafe goldenRewardBindingSafe := by
  exact (rewardBindingSafeD_sound _).mp (by native_decide)

example : rewardBoundToTraceD goldenRewardBindingTraceMismatch = false := by native_decide
example : rewardBindingSafeD goldenRewardBindingTraceMismatch = false := by native_decide

end PFCore
