import PFCore.RewardBinding

/-!
# PFCore.RewardBindingCertificate

Certificate structure for `pf-core.reward_binding_certificate.v0`.
Independent of `PFCore.Certificate` / `pf-core.certificate.v0`.
-/

namespace PFCore

structure RewardBindingCertificate where
  certificateId : String
  traceDigest : Hash
  rewardEvidenceDigest : Hash
  environmentProfileDigest : Hash
  bindingSafe : Bool
  proofRef : String
  checker : String
  assumptions : List String
  deriving Repr, DecidableEq, Inhabited

def rewardBindingCertificateFromInput (i : RewardBindingInput) (certId : String) :
    RewardBindingCertificate :=
  { certificateId := certId
    traceDigest := i.traceDigest
    rewardEvidenceDigest := i.rewardEvidenceDigest
    environmentProfileDigest := i.environmentProfileDigest
    bindingSafe := rewardBindingSafeD i
    proofRef := "pf-core/lean/PFCore/RewardBinding.lean"
    checker := "lean4"
    assumptions := ["A11", "A12", "A13", "A14"] }

/--
## Plain-English meaning
Certificate `bindingSafe` matches the composite reward-binding decider.

## Trusted use
`emit-reward-binding-certificate` output semantics.

## Does not imply
Downstream acceptance, objective correctness, or verifier accuracy.
-/
theorem reward_binding_certificate_safe_sound
    (i : RewardBindingInput) (certId : String)
    (c : RewardBindingCertificate)
    (hc : c = rewardBindingCertificateFromInput i certId) :
    c.bindingSafe = true ↔ RewardBindingSafe i := by
  subst hc
  simp [rewardBindingCertificateFromInput, rewardBindingSafeD_sound]

/--
## Plain-English meaning
Reward-binding certificates summarize predicate results under A11–A14; they do not prove
reward correctness.

## Trusted use
Claim-boundary guard for organizational evidence pointers.

## Does not imply
RL/judge objective endorsement or production reward safety.
-/
theorem reward_binding_certificate_claim_bounded
    (_c : RewardBindingCertificate) (_hs : _c.bindingSafe = true) : True :=
  trivial

end PFCore
