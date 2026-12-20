# VEXA Spec 017 adoption record — Spec-Kit AEE

Date: 2026-12-20. Chat: Spec-Kit AEE (`804afa9b-71be-4cfb-96a6-265596314144`).
Profile: **applied-engineering** (VEXA Spec 017, adoption/profiles.json at the pin below).
State claimed: **candidate**. This record does not claim adopted: the Spec 017
conformance checker run is outstanding (section 7, blocker B1), and under the
spec's own definition of done a checker PASS at the pinned VEXA plus the real
payload run are both required before any registry may say adopted.

## 1. Pins

- VEXA: AXIOVEX/vexa at `e8baa540125a43d5933d696be260226b4f042bf6` — main, **unreleased**.
- PCS: AXIOVEX/axiovex-pcs at `cf20a8afb02a08b45cfc156f0b8794c42aeae36b` — referenced only, never copied. The applied-engineering profile does not require PCS (`pcs_required: false`); the pin is asserted in the manifest so a stale pin would fail rather than drift silently.
- This repository before adoption: `bb9466e217f7dc854d0ae585ec62df553099152f` (remote main, verified by ls-remote 2026-12-20).

## 2. Scope

In scope: this repository (electrohire/spec-kit-aee) as the adoption home,
because the chat-specific evidence is this program's suite toolchain pin table
and the checker run against this program's own spec set (specs/004–008 claim
files). Tier: Tier 1 (small bounded work, one program repo, no production
surface). Discovery obligations: no (applied-engineering profile).

Out of scope, untouched: the other suite repositories (applied-epistemic-
engineering, spec-kit-evaluator, spec-kit-aee-benchmark, injection-defense,
needle-modeling-records) — each adopts in its own record if directed;
ElectroHire production repositories (hands-off standing rule); all running
jobs; Study L production (separately gated, not part of this adoption).

## 3. Toolchain pin table (this program)

| Pin | Value | Owner | Reason | Re-judge trigger | Live source |
|---|---|---|---|---|---|
| specify-cli, fleet installs | 1.2.6 | Tristen, Decision 7 (2026-12-12) | Fleet stability; tested against both fleet and lock | A natural break with evidence, not version recency | `DEVELOPMENT.md` line 3; program decision record Decision 7 |
| specify-cli, development/acceptance lock | 1.5.0 | This repo's Dependabot flow (PR #63, merged 2026-12-19) | Development/acceptance currency; explicitly not a fleet upgrade | Next grouped Dependabot bump, repaired for the known lock-regeneration defect before merge | `requirements/dev.txt`, `requirements/acceptance.txt` (`specify-cli==1.5.0`) |
| AEE engine (applied-epistemic-engineering) | 1.7.0 | Engine repo release, 2026-12-12 | Current shipped engine; extension floor `>=1.7.0,<2` | Next engine release adopted through the suite's own PR flow | `requirements/dev.txt` (`==1.7.0`); `extension.yml` floor; engine repo `pyproject.toml` version 1.7.0 |
| spec-kit-aee extension (this repo) | 1.7.0 | This repo | Current extension release | Next extension release | `extension.yml` version |
| ruff | 0.17.7 | Dependabot flow (this repo PR #63; engine PR #133, both 2026-12-18/19) | Lint currency; verified locally on the bumped ruff before merge in the engine repo | Next Dependabot bump | `requirements/dev.txt` (`ruff==0.17.7`) |
| hypothesis | 6.174.1 | Dependabot flow (PR #63) | Test dependency currency | Next Dependabot bump | `requirements/dev.txt` |
| pyyaml | 6.0.5 | Dependabot flow (PR #63) | Dependency currency | Next Dependabot bump | `requirements/dev.txt`, `requirements/acceptance.txt` |
| Benchmark harness, Pair D serving (program truth, benchmark repo) | Qwen3.8-27B UD-Q5_K_XL; weights file 20,876,938,144 bytes, SHA-256 `8601193d3d5760c37fb8ce1b43afebc69df5fb24e1fbc5a547c32e2200305276`; alias `qwen3.8-27b-q5`; context 65,536; `--parallel 1`; tensor split 9,14 | Registered Study L standard (program decision record; Decision 3 model-origin exception is registered-study scope only) | Frozen registered serving shape for Study L; not a general model adoption | Only by a new registered amendment; never by version recency | Program production records `hidden_files/production-2026-12-12/` and the 2026-12-17 identity canary record in the program goal workspace |
| VEXA | `e8baa540125a43d5933d696be260226b4f042bf6` (main, unreleased) | VEXA program | Spec 017 adoption pin for this record | VEXA release or a successor adoption pin named by the VEXA chat | This record, section 1 |
| PCS | `cf20a8afb02a08b45cfc156f0b8794c42aeae36b` | VEXA Spec 017 profiles.json | Referenced, never copied | Change only as profiles.json at a new VEXA pin states | VEXA `adoption/profiles.json` at the pin above |

Currency gap, named not hidden: the local development venv
(`~/workspace/venvs/spec-kit-aee-dev`) currently carries specify-cli 1.4.4 and
ruff 0.17.6 against the 1.5.0 / 0.17.7 lock. The suite is tested against both
fleet and lock per `DEVELOPMENT.md`; the Lane 1/Lane 2 runs in section 5 ran
on that venv, and CI installs from the lock. Refreshing the venv to the lock
is ordinary maintenance, not done inside this adoption.

## 4. Payload verdicts

Two real runs, both recorded with payload exits, neither hidden:

1. Test-suite payload (the manifest's `payload_verdict`): full maintained
   suite in the adoption worktree at `bb9466e…`, `python -m pytest tests -q`,
   **237 passed, payload exit 0**, run `lane2-pytest-20261220T1856Z`.
2. Claim-assessment payload (section 5): AEE engine assess over this repo's
   Spec 008 claim set, **payload exit 1, outcome "iterate"** — a real
   claim-level verdict on real program claims, recorded as such. It is not
   the manifest payload verdict and it is not relabelled as a pass.

## 5. Real payload run (E5 equivalent for this record)

Command: `aee assess --input specs/008-scoped-preflight/claims.json
--project spec-kit-aee --no-ledger --output <packet>/raw/e5-aee-assess-output.json`
using the AEE engine 1.7.0 installed in the program's development venv,
run `e5-aee-assess-20261220T1855Z`, payload exit **1**.

Result (engine's own summary): assessed 9 claims; 27 failure modes; 9 claims
below the 0.70 confidence threshold; all 9 claims at stage "created", so the
stage cap holds the outcome at "iterate". What this establishes: the pinned
engine executes end to end on this program's real spec set and issues a
run-scoped verdict through the named component (not a pin check, not a fake).
What it does not establish: that Spec 008's claims pass, that the extension
is adopted by VEXA, or any efficacy claim. Raw output and log are in the
program evidence packet (section 8).

## 6. Divergences (surfaced, not silently resolved)

- **DIV-1 — VEXA stack manifest AEE shadow pin 1.6.0 vs shipped engine
  1.7.0.** The stack manifest at the adoption pin still carries the AEE
  shadow pin at 1.6.0 while the shipped engine is 1.7.0 (this repo's lock
  pins `applied-epistemic-engineering==1.7.0`, floor `>=1.7.0,<2`). First
  held in this program's nightly research record, 2026-12-18. The
  correction belongs to the VEXA stack record; nothing here edits it and
  nothing here downgrades to 1.6.0.
- **DIV-2 — specify-cli fleet/lock split.** Fleet 1.2.6 vs lock 1.5.0,
  section 3. A deliberate, owner-ruled split (Decision 7), documented in
  `DEVELOPMENT.md`; surfaced here because a single-pin reading of the stack
  would call it drift.
- **DIV-3 — hash-pinned gates vs canonicalize-before-hash.** This program's
  benchmark practice pins gate records by SHA-256 over files as they stand
  (hashes extracted programmatically, frozen manifests, anchored records
  amended only by addendum). The stack's practice is canonicalize-before-
  hash through one shared implementation. No local canonicalization was
  reimplemented for this adoption; the canonical hash of the adoption
  manifest through the shared PCS/VEXA implementation is outstanding
  (blocker B1), so this record carries no canonical hash rather than an
  invented one.

## 7. Blockers and verification debt

- **B1 — checker run and canonical hash outstanding.** Owner: Tristen
  (approval), then this chat. The VEXA tree at the pin was cloned into the
  program workspace for this adoption, and that clone failed an
  execution-risk check in this environment: its content may be read as
  text but not run, and git or package commands may not run inside it,
  without the owner's explicit go-ahead. Running
  `tools/adoption_check.py` (the Spec 017 checker), `run_adoption_tests.py`
  (its Lane 1/Lane 2 fixtures, including the negative fixtures), and the
  shared canonicalization implementation are all executions of that tree,
  so all three are held. Next action: on the owner's go-ahead, run the
  checker exactly as specified in the evidence packet (E4), run the
  adoption test runner, compute the manifest's canonical hash with the
  shared implementation, and append the results to this record as an
  addendum. Until then the state stays **candidate** and the checker leg
  is **NO VERDICT (not run)**, not a pass.
- No other leg required editing another repo, a production write, or a
  running job. Nothing else was stopped.

## 8. Evidence packet

Full E1–E9 packet with raw outputs:
`~/workspace/goals/spec-kit-aee-benchmark-benchmarking-and-efficiency-work/hidden_files/vexa-adoption-2026-12-20/EVIDENCE-PACKET.md`
(raw payload outputs alongside it in `raw/`).

## 9. History

Append-only. 2026-12-20: record and manifest created at state candidate;
Lane 1/Lane 2 and the two payload runs of sections 4–5 executed; checker
leg held per B1. Amendments to this record are new dated entries here or
new files, never rewrites of a filed entry.

## Addendum — 2026-12-20 (B1 discharged; checker leg run)

Owner approval: Tristen approved processing the cloned VEXA tree at
`~/workspace/goals/spec-kit-aee-benchmark-benchmarking-and-efficiency-work/hidden_files/vexa-adoption-2026-12-20/vexa`
on 2026-12-20 14:07 ET in the Spec-Kit AEE chat, scoped to running that
tree's checker, its adoption test runner, and the shared canonicalization
implementation against this manifest. Blocker B1 (section 7) is
discharged by the runs below. Clone head verified immediately before the
runs: `e8baa540125a43d5933d696be260226b4f042bf6` (exact pin), tree clean.

### Checker (tools/adoption_check.py, from the pinned tree)

- Run 1, on the manifest as filed at main `238815b…` (state candidate;
  byte-identical copy verified, plain SHA-256
  `79306029ce97d6b1a8b0ffc5e654e3b8ffda987a0c6af967c41d485926e1edb9`):
  run ID `checker-20261220T190822Z`, payload exit **0**, payload verdict
  **PASS**, failures [], gaps [].
- Run 2, on this manifest after the state update below (state adopted):
  payload exit **0**, payload verdict **PASS**, failures [], gaps [].
- Wrapper result stated separately: direct shell invocation of the
  pinned tree's script; no wrapper verdict is claimed beyond the payload
  exit codes above. Raw outputs:
  `raw/checker-output-2026-12-20.json` and
  `raw/checker-output-adopted-2026-12-20.json` in the evidence packet.

### Adoption test runner (run_adoption_tests.py, same tree)

- Without a PCS path: **25/25 cases passed**; the PCS adapter leg
  reported NO VERDICT (not run, not passed) and the runner's overall
  verdict was NO VERDICT, payload exit **3**.
- With `--pcs-path` at the PCS checkout verified at pin
  `cf20a8afb02a08b45cfc156f0b8794c42aeae36b` (core file unmodified):
  **36/36 cases passed**, overall verdict **PASS**, payload exit **0**.
  This run includes the negative fixtures (adversarial and pcs-refusal
  cases), all passing. Raw logs: `raw/adoption-tests-2026-12-20.log` and
  `raw/adoption-tests-pcs-2026-12-20.log` in the evidence packet.
- No test was weakened, skipped, or deleted to pass.

### Canonical hash (shared implementation, no local reimplementation)

Canonicalization used: the pinned VEXA tree's own shared implementation,
`tools/validate_ledger.py` — strict load (`json_loads_strict`) followed by
`json_dumps_exact` with `sort_keys=True`; SHA-256 over the UTF-8
canonical text.

- Manifest as filed (state candidate): canonical SHA-256
  `69bf116e9535cd118c8fcbe370acce440c9f87b1089818e98faa3a4e10077045`
  (canonical text 2,684 bytes, filed as
  `raw/manifest-canonical-2026-12-20.json`).
- This manifest as updated by this addendum (state adopted): canonical
  SHA-256 `f2a6fa7ba75ef223883cc5991890ca1b5bb73b92b17c4188fc895a27d8bfd0c9`
  (canonical text 3,466 bytes, filed as
  `raw/manifest-adopted-canonical-2026-12-20.json`; plain byte SHA-256 of
  the adopted manifest file as filed:
  `de7d4c2363f7194064c7c5f3bc896c433f69d8ff3311363ca7e1a2cb696c5c28`).

### State update

The manifest state moves from **candidate** to **adopted**, on exactly
this basis: checker payload PASS (exit 0) on the manifest as filed, the
real payload run already on record in section 4 (Lane 2 full suite, exit
0, run `lane2-pytest-20261220T1856Z`) and section 5, and checker payload
PASS (exit 0) again on the adopted manifest. DIV-3's record text is
updated in the manifest to reflect the computed canonical hash; DIV-1 and
DIV-2 stand as filed. This addendum appends to the record; no filed entry
above was rewritten.

History: 2026-12-20 addendum — B1 discharged, checker PASS x2, test
runner 25/25 (PCS leg NO VERDICT) and 36/36 PASS, canonical hashes
computed, state candidate -> adopted.
