# Tasks — Spec 008: Scoped Preflight and Evidence-Gated Execution Loop

- [x] T01 Claims bundle drafted (PF-008-01..09) and assessed BEFORE
      implementation with the real engine (aee 1.6.0, the engine the
      repo's requirements pin): `assessment.json`. Outcome recorded
      as-is; the claims sit at stage `created` under the draft cap.
- [x] T02 Phase 1 — preflight decision record (PF-01, PF-02): the
      runner's `preflight` operation checks in-scope requirement
      IDs, linked tests or approved non-test verification (read
      from the engine's links-check report), unresolved
      assumptions, and the authority surface, and writes the
      durable, revision-bound proceed / clarify / block decision
      (OD-PF-3 storage default: file plus ledger append).
      Planted-instruction fixture lands here; OD-PF-1's taxonomy
      default in force (anything the authority surface does not
      list as authorized blocks). Claims PF-008-01, PF-008-02
      re-assessed with `observed` evidence.
- [ ] T03 Phase 2 — evidence capture and the gated gate (PF-04):
      capture collects command lines, exit statuses, and artifact
      hashes into engine execution records through the engine's
      ingestion; the gate queries the engine's execution check
      (freshness and outcomes) and reads the links-check report,
      and cannot pass on missing, stale, untrusted, or unknown
      evidence. OD-PF-2 (engine floor) settles BEFORE this phase
      consumes the Spec 009/010 surfaces. Stale-evidence and
      changed-tree fixtures land here. Claim PF-008-04 re-assessed
      with `observed` evidence.
- [ ] T04 Phase 3 — loop orchestration (PF-03, PF-06, PF-08):
      declared budget and deadline bounds with exhaustion as its
      own outcome; skipped phases recorded as skipped; assessment
      coverage reported as a count; scope amendments as
      inspectable records that re-run preflight and supersede the
      prior decision by pointer; handoff in the engine's status
      vocabulary without promotion, and resume re-validating
      freshness against the current tree. Deadline-exhaustion,
      silent-drift, amendment, and resume fixtures land here.
      Claims PF-008-03, PF-008-06, PF-008-08 re-assessed with
      `observed` evidence.
- [ ] T05 Phase 4 — contract composition and workflow surface
      (PF-05, PF-07): preflight and gate results emitted as
      standard evaluator results at caller-named existing `after_*`
      phases (OD-009-2 envelope; link state read from the engine
      report directly, per OD-010-3, never enveloped); the
      operation skill and command sequence for the full loop;
      installation and troubleshooting docs updated in the same
      motion; packaged skill copies consistent with the command
      files. This phase completes the PF-09 matrix across the
      earlier phases' fixtures. Claims PF-008-05, PF-008-07,
      PF-008-09 re-assessed with `observed` evidence; spec Status
      updated; claims-after-implement and assessment-after-implement
      bundles written per the Spec 005/006 pattern.
- [ ] T06 Release-stage validation (not a build phase): exercise
      the exact public extension archive, automatic compatible
      dependencies, and all supported OS / Python combinations
      before any official submission, per issue #31's final
      acceptance item and the repo's immutable release rules.

Note 2026-12-12: OD-PF-1/2/3 are settled (see spec addendum) and
the floor is engine `>=1.7.0,<2`. T03 remains open: the capture
interface gaps named in the spec addendum must be defined before
PF-04 is built; T04/T05 depend on it.
