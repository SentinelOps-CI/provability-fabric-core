import PFCore.Basic

/-!
# PFCore.RewardBinding

Normalized reward-binding model and predicates. Parallel to `TraceSafe` /
`EffectKind` — not folded into the trace kernel.
-/

namespace PFCore

structure Issuer where
  principalId : String
  tenantId : String
  deriving Repr, DecidableEq, BEq, Inhabited

structure VerifierRef where
  profileId : String
  configDigest : Hash
  deriving Repr, DecidableEq, BEq, Inhabited

structure VerificationBinding where
  resultDigest : Hash
  profileId : String
  configDigest : Hash
  deriving Repr, DecidableEq, BEq, Inhabited

structure ArtifactRef where
  id : String
  className : String
  digest : Hash
  deriving Repr, DecidableEq, BEq, Inhabited

structure ArtifactClosure where
  closed : Bool
  integrityOk : Bool
  classesOk : Bool
  refs : List ArtifactRef
  deriving Repr, DecidableEq, Inhabited

structure AuthorityRef where
  authorityId : String
  digest : Hash
  validFrom : Nat
  validUntil : Nat
  revoked : Bool
  claimClass : String
  environmentDigest : Hash
  authorizedIssuers : List Issuer
  deriving Repr, DecidableEq, Inhabited

structure Lifecycle where
  issuedAt : Nat
  stale : Bool
  requiredClaimClass : String
  deriving Repr, DecidableEq, Inhabited

structure RewardBindingInput where
  traceDigest : Hash
  rewardTraceDigest : Hash
  rewardEvidenceDigest : Hash
  environmentProfileDigest : Hash
  verifierProfileDigests : List Hash
  verificationResultDigests : List Hash
  verifierProfiles : List VerifierRef
  verificationBindings : List VerificationBinding
  issuer : Issuer
  authority : AuthorityRef
  lifecycle : Lifecycle
  artifactClosure : ArtifactClosure
  deriving Repr, Inhabited

/-- Reward envelope trace digest equals supplied PF trace digest. -/
def RewardBoundToTrace (i : RewardBindingInput) : Prop :=
  i.rewardTraceDigest = i.traceDigest

def rewardBoundToTraceD (i : RewardBindingInput) : Bool :=
  decide (i.rewardTraceDigest = i.traceDigest)

/--
## Plain-English meaning
`rewardBoundToTraceD` is true exactly when the reward's bound trace digest equals the PF trace digest.

## Trusted use
First conjunct of reward-binding safety under A11.

## Does not imply
Objective correctness of the reward or honesty of the evidence emitter.
-/
theorem rewardBoundToTraceD_sound (i : RewardBindingInput) :
    rewardBoundToTraceD i = true ↔ RewardBoundToTrace i := by
  simp [rewardBoundToTraceD, RewardBoundToTrace]

def profileMatchesD (profiles : List VerifierRef) (profileId : String) (digest : Hash) : Bool :=
  profiles.any fun p => decide (p.profileId = profileId) && decide (p.configDigest = digest)

def ProfileMatches (profiles : List VerifierRef) (profileId : String) (digest : Hash) : Prop :=
  ∃ p, p ∈ profiles ∧ p.profileId = profileId ∧ p.configDigest = digest

/--
## Plain-English meaning
`profileMatchesD` finds a declared verifier profile with matching id and config digest.

## Trusted use
Helper for verifier configuration pinning.

## Does not imply
The named verifier is accurate or complete.
-/
theorem profileMatchesD_sound (profiles : List VerifierRef) (profileId : String) (digest : Hash) :
    profileMatchesD profiles profileId digest = true ↔ ProfileMatches profiles profileId digest := by
  simp [profileMatchesD, ProfileMatches, List.any_eq_true, Bool.and_eq_true]

def bindingPinnedD (profiles : List VerifierRef) (b : VerificationBinding) : Bool :=
  profileMatchesD profiles b.profileId b.configDigest

def BindingPinned (profiles : List VerifierRef) (b : VerificationBinding) : Prop :=
  ProfileMatches profiles b.profileId b.configDigest

/--
## Plain-English meaning
A verification binding is pinned when its profile id and config digest match a declared profile.

## Trusted use
Per-binding helper for `VerifierConfigurationPinned`.

## Does not imply
Verifier accuracy.
-/
theorem bindingPinnedD_sound (profiles : List VerifierRef) (b : VerificationBinding) :
    bindingPinnedD profiles b = true ↔ BindingPinned profiles b := by
  simp [bindingPinnedD, BindingPinned, profileMatchesD_sound]

def sortedResultDigests (bindings : List VerificationBinding) : List Hash :=
  (bindings.map (·.resultDigest)).mergeSort (· ≤ ·)

def AllBindingsPinned (profiles : List VerifierRef) (bindings : List VerificationBinding) : Prop :=
  ∀ b ∈ bindings, BindingPinned profiles b

def allBindingsPinnedD (profiles : List VerifierRef) (bindings : List VerificationBinding) : Bool :=
  bindings.all (bindingPinnedD profiles)

/--
## Plain-English meaning
`allBindingsPinnedD` holds when every verification binding is pinned.

## Trusted use
Helper for verifier configuration pinning.

## Does not imply
Verifier accuracy.
-/
theorem allBindingsPinnedD_sound (profiles : List VerifierRef) (bindings : List VerificationBinding) :
    allBindingsPinnedD profiles bindings = true ↔ AllBindingsPinned profiles bindings := by
  simp [allBindingsPinnedD, AllBindingsPinned, List.all_eq_true, bindingPinnedD_sound]

/-- Every verification result points at a declared immutable verifier profile + config digest. -/
def VerifierConfigurationPinned (i : RewardBindingInput) : Prop :=
  i.verificationBindings ≠ [] ∧
  i.verifierProfiles ≠ [] ∧
  AllBindingsPinned i.verifierProfiles i.verificationBindings ∧
  sortedResultDigests i.verificationBindings = i.verificationResultDigests.mergeSort (· ≤ ·)

def verifierConfigurationPinnedD (i : RewardBindingInput) : Bool :=
  decide (i.verificationBindings ≠ []) &&
  decide (i.verifierProfiles ≠ []) &&
  allBindingsPinnedD i.verifierProfiles i.verificationBindings &&
  decide (
    sortedResultDigests i.verificationBindings =
      i.verificationResultDigests.mergeSort (· ≤ ·))

/--
## Plain-English meaning
`verifierConfigurationPinnedD` requires non-empty bindings/profiles, each binding pinned to a
declared profile digest, and sorted result digest lists agreeing.

## Trusted use
Second conjunct of reward-binding safety.

## Does not imply
Verifier accuracy, rubric quality, or suite completeness.
-/
theorem verifierConfigurationPinnedD_sound (i : RewardBindingInput) :
    verifierConfigurationPinnedD i = true ↔ VerifierConfigurationPinned i := by
  constructor <;> simp [verifierConfigurationPinnedD, VerifierConfigurationPinned,
    Bool.and_eq_true, allBindingsPinnedD_sound, sortedResultDigests, and_assoc]

/-- Mandatory refs resolve to integrity-checked artifacts of expected class. -/
def EvidenceChainClosed (i : RewardBindingInput) : Prop :=
  i.artifactClosure.closed = true ∧
  i.artifactClosure.integrityOk = true ∧
  i.artifactClosure.classesOk = true ∧
  i.artifactClosure.refs ≠ []

def evidenceChainClosedD (i : RewardBindingInput) : Bool :=
  decide (i.artifactClosure.closed = true) &&
  decide (i.artifactClosure.integrityOk = true) &&
  decide (i.artifactClosure.classesOk = true) &&
  decide (i.artifactClosure.refs ≠ [])

/--
## Plain-English meaning
`evidenceChainClosedD` is true when closure flags are set and at least one ref is present.

## Trusted use
Third conjunct of reward-binding safety under A12.

## Does not imply
Catalog contents are complete beyond operator-supplied roots.
-/
theorem evidenceChainClosedD_sound (i : RewardBindingInput) :
    evidenceChainClosedD i = true ↔ EvidenceChainClosed i := by
  constructor <;> simp [evidenceChainClosedD, EvidenceChainClosed, Bool.and_eq_true, and_assoc]

def IssuerAuthorized (issuer : Issuer) (xs : List Issuer) : Prop :=
  ∃ x, x ∈ xs ∧ x = issuer

def issuerAuthorizedD (issuer : Issuer) (xs : List Issuer) : Bool :=
  xs.any fun x => decide (x = issuer)

/--
## Plain-English meaning
`issuerAuthorizedD` is list membership of the issuer in the authority allowlist.

## Trusted use
Helper for `RewardIssuerAuthorized`.

## Does not imply
Organizational identity correctness.
-/
theorem issuerAuthorizedD_sound (issuer : Issuer) (xs : List Issuer) :
    issuerAuthorizedD issuer xs = true ↔ IssuerAuthorized issuer xs := by
  simp [issuerAuthorizedD, IssuerAuthorized, List.any_eq_true]

/-- Issuer permitted by pinned authority for claim class + environment within validity window. -/
def RewardIssuerAuthorized (i : RewardBindingInput) : Prop :=
  i.authority.revoked = false ∧
  i.lifecycle.stale = false ∧
  i.authority.validFrom ≤ i.lifecycle.issuedAt ∧
  i.lifecycle.issuedAt ≤ i.authority.validUntil ∧
  i.authority.claimClass = i.lifecycle.requiredClaimClass ∧
  i.authority.environmentDigest = i.environmentProfileDigest ∧
  IssuerAuthorized i.issuer i.authority.authorizedIssuers

def rewardIssuerAuthorizedD (i : RewardBindingInput) : Bool :=
  decide (i.authority.revoked = false) &&
  decide (i.lifecycle.stale = false) &&
  decide (i.authority.validFrom ≤ i.lifecycle.issuedAt) &&
  decide (i.lifecycle.issuedAt ≤ i.authority.validUntil) &&
  decide (i.authority.claimClass = i.lifecycle.requiredClaimClass) &&
  decide (i.authority.environmentDigest = i.environmentProfileDigest) &&
  issuerAuthorizedD i.issuer i.authority.authorizedIssuers

/--
## Plain-English meaning
`rewardIssuerAuthorizedD` checks revocation, staleness, validity window, claim class,
environment digest, and issuer membership in the authority allowlist.

## Trusted use
Fourth conjunct of reward-binding safety under A14.

## Does not imply
Authority records were correctly distributed; that is A13/A14 organizational.
-/
theorem rewardIssuerAuthorizedD_sound (i : RewardBindingInput) :
    rewardIssuerAuthorizedD i = true ↔ RewardIssuerAuthorized i := by
  constructor <;> simp [rewardIssuerAuthorizedD, RewardIssuerAuthorized, Bool.and_eq_true,
    issuerAuthorizedD_sound, and_assoc]

/-- Composite: all four predicates. -/
def RewardBindingSafe (i : RewardBindingInput) : Prop :=
  RewardBoundToTrace i ∧
  VerifierConfigurationPinned i ∧
  EvidenceChainClosed i ∧
  RewardIssuerAuthorized i

def rewardBindingSafeD (i : RewardBindingInput) : Bool :=
  rewardBoundToTraceD i &&
  verifierConfigurationPinnedD i &&
  evidenceChainClosedD i &&
  rewardIssuerAuthorizedD i

/--
## Plain-English meaning
`rewardBindingSafeD` is true exactly when all four reward-binding predicates hold.

## Trusted use
Runtime `check-reward-binding` / certificate emission gate.

## Does not imply
Objective correctness, verifier accuracy, environment fidelity, or RL/judge objective endorsement.
-/
theorem rewardBindingSafeD_sound (i : RewardBindingInput) :
    rewardBindingSafeD i = true ↔ RewardBindingSafe i := by
  constructor <;> simp [rewardBindingSafeD, RewardBindingSafe, Bool.and_eq_true,
    rewardBoundToTraceD_sound, verifierConfigurationPinnedD_sound,
    evidenceChainClosedD_sound, rewardIssuerAuthorizedD_sound, and_assoc]

/-- Closing more refs cannot flip closed→open when closure flags already hold. -/
theorem evidence_chain_refs_extend_preserves_closed
    (closedFlag integrityOk classesOk : Bool) (refs : List ArtifactRef) (extra : ArtifactRef)
    (hclosed : closedFlag = true) (hint : integrityOk = true) (hclass : classesOk = true)
    (_hrefs : refs ≠ []) :
    closedFlag = true ∧ integrityOk = true ∧ classesOk = true ∧ (extra :: refs) ≠ [] := by
  exact ⟨hclosed, hint, hclass, by intro h; cases h⟩

end PFCore
