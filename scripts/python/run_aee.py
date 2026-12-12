#!/usr/bin/env python3
"""Path-safe Spec Kit adapter for the external ``aee`` command.

Exit-code contract (runner level)
---------------------------------
The runner passes the engine's scored verdicts through unchanged and
reserves one code for every error, so a caller that only sees the exit
code can never mistake a failure for a scored outcome:

- ``0`` — engine outcome ``pass``/``warn``, or a successful non-scored
  operation (graph, gaps, verify, review).
- ``1`` — engine scored outcome ``iterate``/``clarify``/
  ``gather_evidence`` (assess, challenge, gate). Recovery is needed;
  this is a verdict, not an error.
- ``2`` — an error, never a scored assess/challenge verdict: runner
  refusals (missing, out-of-root, or symlinked paths; invalid phase;
  missing ``aee``; an ``aee`` version outside the required range;
  ``assess`` without the required spec-kit-evaluator extension) and
  engine-reported input/usage errors. (The engine's own ``gate``
  command also uses ``2`` for a ``block`` verdict; that is the
  engine's documented gate semantics, passed through unchanged; so is
  the evaluator composer's ``2`` for a composed ``block`` under
  ``compose``, whose 0/1 codes likewise pass through.)
  Runner refusals print ``refused: ...`` to stderr and never leak a
  Python traceback.

JSON output contract
--------------------
Subcommands that print a JSON summary (assess, challenge, graph, and
gaps with ``--output``) always include ``aee_exit_code`` and ``ok``.
Output paths are named only when the file was actually written during
the invocation; otherwise the field is ``null`` — the runner never
emits a path to a file that does not exist.

Timeout contract (RT3-11)
-------------------------
Every engine subprocess runs under a timeout (``--timeout``, default
600 seconds; the version/help capability probes are bounded by
``min(30, --timeout)`` so a hung engine cannot stall them either).
On expiry the runner kills the child and returns exit 2 —
never a scored verdict. JSON-summary subcommands print their summary
with ``aee_exit_code: null``, ``timed_out: true``, ``ok: false`` and
no output paths (a timed-out run is refused as a whole, even if the
engine managed a partial write); passthrough subcommands (gate,
verify, review, gaps without ``--output``) print
``refused: ... timed out ...`` to stderr.

Latest-assessment pointer (RT3-13)
----------------------------------
A successful ``assess`` also maintains
``.specify/extensions/aee/assessments/latest-<phase>.json``, a plain
JSON pointer naming the assessment it just wrote. ``gate --latest
<phase>`` resolves that pointer (refusing when none exists) and notes
the assessment's age on stderr, so gating a stale assessment is a
visible act rather than an ambiguous path resolution.

Version contract
----------------
At startup the runner runs ``aee --version`` and refuses (exit 2) when
the installed engine is outside ``REQUIRED_AEE_VERSION``, naming both
the found and required versions. The range mirrors ``extension.yml``
(``requires.tools`` entry ``aee``); keep the two in sync. The floor is
engine 1.6.0 (Spec 006): the first engine whose lane-1 outcome is
computed from lane-1 facts alone, instead of copying the headline,
and whose gate offers ``--require-lane1-pass``.

Lane pair (Spec 006)
--------------------
``assess`` surfaces the two lanes as a pair alongside the headline,
in ``lane_pair`` (also inside ``verdict_display``): the headline
outcome, the lane-1 outcome copied from the assessment's own lane
record, a plain lane-2 state (``open``/``complete``) with the lane-2
facts behind it, and a one-line ``display`` such as ``headline:
iterate — lane 1: pass, lane 2: open (4 draft claim(s); 4 claim(s)
below stage 'explained')``. Lane 1 is what the machine checks proved;
lane 2 is where human review and acceptance stand; the headline
stays cautious until both are done. The pair also carries
``acceptance_basis`` when the assessment records stage events: the
basis each recorded act stands on — a test verdict (the frozen
requirement tests passed, recorded by the tool) or a human act (a
named person recorded an explanation, acceptance, or digestion).
Acceptance is not presented as a human act by default; the human
acts are the reserved cases. ``gate --require-lane1-pass``
forwards the engine's lane-1 requirement unchanged and preserves its
exit codes exactly: 0 lane-1 pass, 1 lane-1 iterate family, 2 block
or integrity refusal.

Evaluator extension (required companion, Spec 005)
--------------------------------------------------
AEE is one evaluator among many by design: the result ``assess``
produces is written for the common evaluator, and composing it with
other evaluators' results through the spec-kit-evaluator extension is
part of the standard flow, so every evaluator's output is handled the
same way. The pair is one system — ``extension.yml`` declares
``spec-kit-evaluator`` required, and ``assess`` enforces it: when
``.specify/extensions/evaluator/`` is absent from the project,
``assess`` refuses (exit 2, naming the missing extension and the
install command) before the engine runs or any output is written.
Presence is still sampled before outputs are created (RT3-04) and is
reported as ``evaluator_extension_present`` in the assess JSON. The
other subcommands emit no Evaluator Contract results and are not
blocked; ``gate`` works on AEE's own assessments.

Extension version stamp (FR-4.2) and ledger verdict (FR-8.2)
------------------------------------------------------------
The engine CLI has no metadata-injection channel, so the runner
cannot ask it to record ``metadata.extension_version``. The runner
therefore stamps the assessment itself — and does so BEFORE
ledgering, never after: ``assess`` invokes the engine with
``--no-ledger`` (capability-probed: engines that ledger only on an
explicit ``--ledger`` — the released 1.4.0 CLI — never ledger here
anyway), stamps ``extension_version`` (and the truthful
``metadata.ledger`` record for the runner-chosen path) into the
assessment file, then appends THAT stamped assessment to the ledger
with the engine's own ``aee.ledger.HashChainLedger`` and verifies the
chain, reporting the verdict as ``ledger_verification`` in the JSON
summary. The ledger entry's SHA-256 therefore covers exactly the
assessment file the runner names; a post-ledger stamp would falsify
that record and is never applied. Assessments produced by the bare
CLI carry no ``extension_version`` key — the runner does not
fabricate one for runs it did not produce. With ``--no-ledger`` the
runner stamps the file only (its ``metadata.ledger`` echo stays the
engine's "disabled" record) and reports ``ledger_verification`` as
``null`` — no verdict is invented for a ledgering that did not happen.
Because the stamp/append step uses the engine's Python package, the
runner requires ``aee`` to be importable by its own interpreter (the
normal pip install provides the CLI and the package together); if it
is not importable, ``assess`` refuses cleanly (exit 2) before the
engine runs.

Drafting (FR-2 / FR-6.3)
------------------------
``draft-claims`` invokes the engine's drafting helper
(``aee.extract.draft_claims_from_spec``) — the engine CLI exposes no
drafting subcommand — and writes its output verbatim as a claims
bundle. The runner contains no code path that ratifies, supports, or
upgrades a drafted claim (FR-2.2): drafts are born ``status: draft``
with ``asserted``/``model`` evidence, TODO falsifiers pass through
untouched so strict loading rejects unfinished drafts downstream,
and ``depends_on`` proposals scaffolded from explicit spec
cross-references are surfaced in the JSON summary as proposals.
Drafting requires an engine build whose ``aee.extract`` provides the
helper (engine builds after 1.4.0); an older importable engine makes
``draft-claims`` refuse cleanly (exit 2), naming the missing helper.

Preflight (Spec 008 Phase 1)
----------------------------
``preflight`` is the before-work half of the loop: it checks the
active spec before implementation and writes a durable decision
record — proceed, clarify, or block, with reasons — bound to the
code revision and the content hashes of the artifacts it read
(spec, plan, tasks, claims bundle, link declarations, inventory,
and the engine's links-check report). The checks are: the in-scope
requirement IDs enumerated from the spec's claims bundle; every
in-scope requirement carrying a linked test or an approved
non-test verification, judged by reading the engine's links-check
report (never by re-implementing link resolution here); the spec's
unresolved assumptions; the authority surface's presence and
completion (Spec 007's section); and destructive scope under
OD-PF-1's deny-by-default floor. Everything preflight reads is data (PF-02):
instruction-shaped text inside a spec, a task list, or a claims
bundle cannot create an approval, widen the scope, or authorize an
action; such text is reported in the record's ``untrusted_content``
and never acted on. Destructive scope blocks until an inspectable
human authorization event is supplied as a runner input
(``--authorization``) — a record naming the authorizer, the
action, and the scope; a claim of approval inside read content is
not such an event.

Decision exit codes mirror the engine gate's shape, since the
decision is a gate over starting work: 0 proceed, 1 clarify,
2 block or a runner refusal. A refusal writes no record and prints
no JSON summary; a block is a written, ledgered decision — and
both mean "do not start". A timed-out links check refuses the run
as a whole (RT3-11): no record, a timed-out JSON summary, exit 2.

Decisions (Spec 008, settled 2026-12-12): OD-PF-1 is deny by
default plus a standard floor (deletes, credential or permission
changes, production writes, external sends, and spending cannot be
authorized by omission); OD-PF-2 raises the engine floor to the
published 1.7.0, which carries the Spec 009/010 surfaces, and an
engine that does not advertise ``links check`` still blocks rather
than skipping the check; OD-PF-3 is a file plus a ledger append,
with a ``latest-preflight.json`` pointer beside the records under
``.specify/extensions/aee/preflight/``.

Dependency provisioning
-----------------------
Spec Kit's ``requires.tools`` metadata is informational: ``specify
extension add aee`` installs no Python packages and no companion
extensions. The runner therefore provisions both itself, so an
installed AEE extension works without manual setup:

- Engine: when the invoking interpreter lacks an in-range ``aee``
  CLI or an importable ``aee`` package (or, for ``compose``,
  ``jsonschema>=4.0``), the runner creates a private virtual
  environment at ``.specify/extensions/aee/.runtime/venv`` (inside
  the installed extension, so ``specify extension remove aee``
  removes it), installs ``applied-epistemic-engineering`` within
  ``REQUIRED_AEE_VERSION`` plus ``COMPOSER_REQUIREMENT`` into it, and
  re-runs itself with that environment's interpreter. Later runs
  reuse the environment after probing its CLI version and importing
  its packages on its own interpreter; an environment failing that
  probe (missing, out of range, or damaged) is rebuilt from scratch
  with ``venv --clear``.
- Evaluator composer: ``compose`` runs the evaluator extension's own
  ``compose_results.py`` on that interpreter, so composition needs
  neither ``jq`` (Bash variant) nor jsonschema in a global Python.
- Evaluator extension: when ``assess`` finds the required companion
  missing, the runner downloads the pinned spec-kit-evaluator release
  archive, verifies its SHA-256, and installs it with ``specify
  extension add evaluator --from`` (served over loopback, the only
  non-HTTPS source Spec Kit accepts). The community catalog is
  discovery-only, so a catalog install would be refused.

Set ``SPECKIT_AEE_AUTO_INSTALL=0`` to disable both installs; the
runner then refuses (exit 2) with the manual install commands, as
before. A runtime environment that is already provisioned and passes
its probe is still used.
"""

from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import http.server
import importlib.metadata
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Verified writes (fleet standard, 2026-10-28), embedded because this
# script ships as a single declared file (extension.yml): temp file
# in the destination directory + fsync + atomic rename + read-back
# hash verify, bounded retries including a fresh subprocess (run
# from an inline bootstrap, so no sibling module is needed), and
# SafeWriteError when every attempt fails. A 0-byte or partial file
# never stands as a successful write. SafeWriteError inherits from
# ValueError as well as RuntimeError so main's refusal contract
# (ValueError -> "refused: ...", exit 2) covers write failures with
# no traceback.
# ---------------------------------------------------------------------------


class SafeWriteError(RuntimeError, ValueError):
    """Every verified-write attempt failed; nothing was committed."""


_CHILD_BOOTSTRAP = (
    "import base64, os, sys, tempfile\n"
    "data = base64.b64decode(sys.argv[1])\n"
    "target = sys.argv[2]\n"
    "directory = os.path.dirname(os.path.abspath(target))\n"
    "fd, tmp = tempfile.mkstemp(dir=directory, prefix='.vw-', suffix='.tmp')\n"
    "ok = False\n"
    "try:\n"
    "    with os.fdopen(fd, 'wb') as handle:\n"
    "        handle.write(data); handle.flush(); os.fsync(handle.fileno())\n"
    "    os.replace(tmp, target)\n"
    "    with open(target, 'rb') as handle:\n"
    "        ok = handle.read() == data\n"
    "except OSError:\n"
    "    try: os.unlink(tmp)\n"
    "    except OSError: pass\n"
    "sys.exit(0 if ok else 1)\n"
)


def _vw_fsync_dir(directory: Path) -> None:
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _vw_try_write_once(path: Path, data: bytes) -> bool:
    directory = path.parent
    tmp_name: str | None = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=directory, prefix=".aee-verified-", suffix=".tmp"
        )
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        tmp_name = None
        _vw_fsync_dir(directory)
        return path.read_bytes() == data
    except OSError:
        return False
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def _vw_try_child_write(path: Path, data: bytes) -> bool:
    try:
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                _CHILD_BOOTSTRAP,
                base64.b64encode(data).decode("ascii"),
                str(path),
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return completed.returncode == 0


def write_bytes_verified(path: Path, data: bytes) -> dict:
    """Write bytes with the verified-write guarantee (see header).

    Returns {"path", "bytes", "sha256", "via"}; raises ValueError on
    empty content and SafeWriteError when every attempt fails."""
    if not data:
        raise ValueError(f"refusing to write an empty file: {path}")
    attempts = 0
    for index in range(3):
        attempts += 1
        if _vw_try_write_once(path, data):
            return {
                "path": str(path),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "via": f"local-{index + 1}",
            }
        time.sleep(0.25 * (index + 1))
    for index in range(2):
        attempts += 1
        if _vw_try_child_write(path, data):
            return {
                "path": str(path),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "via": f"child-{index + 1}",
            }
        time.sleep(0.5)
    raise SafeWriteError(
        f"verified write failed after {attempts} attempts: {path} "
        f"({len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()})"
    )


def write_text_verified(path: Path, text: str) -> dict:
    return write_bytes_verified(path, text.encode("utf-8"))


DEFAULT_TIMEOUT_SECONDS = 600.0

# Mirrors extension.yml requires.tools[aee]. Keep in sync.
REQUIRED_AEE_VERSION = ">=1.7.0,<2"
_AEE_VERSION_MIN = (1, 7, 0)
_AEE_VERSION_MAX = (2, 0, 0)  # exclusive
_VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)\.(\d+)")
ENGINE_REQUIREMENT = f"applied-epistemic-engineering{REQUIRED_AEE_VERSION}"
# The evaluator's Python composer hard-requires this (its
# requirements.txt). `compose` runs that composer on the runner's
# interpreter, so the runtime environment carries it too.
COMPOSER_REQUIREMENT = "jsonschema>=4.0"
_JSONSCHEMA_VERSION_MIN = (4, 0, 0)

AUTO_INSTALL_ENV = "SPECKIT_AEE_AUTO_INSTALL"
# The extension directory (.specify/extensions/aee once installed).
_EXTENSION_DIR = Path(__file__).resolve().parents[2]
RUNTIME_VENV = _EXTENSION_DIR / ".runtime" / "venv"

# Pinned spec-kit-evaluator version installed when assess finds the
# required companion missing. Within extension.yml
# requires.tools[spec-kit-evaluator]; update version, URL, and digest
# together.
EVALUATOR_VERSION = "1.1.2"
# The published v1.1.2 release archive (tag commit 40413ae) and its
# SHA-256, verified against the public download.
EVALUATOR_ARCHIVE_URL = (
    "https://github.com/electrohire/spec-kit-evaluator/archive/refs/tags/"
    f"v{EVALUATOR_VERSION}.zip"
)
EVALUATOR_ARCHIVE_SHA256 = (
    "f2803c5da687bb4f269b31023983dbe827a7dd36d1cff626afec96b7aed9ff95"
)
_EVALUATOR_ARCHIVE_MAX_BYTES = 16 * 1024 * 1024
_EVALUATOR_INSTALL_COMMAND = f"specify extension add evaluator --from {EVALUATOR_ARCHIVE_URL}"


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--project-root", type=Path, default=Path.cwd())
    root.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="seconds before an engine subprocess is killed and the "
        "run refused with exit 2 (default: %(default)s)",
    )
    sub = root.add_subparsers(dest="command", required=True)

    assess = sub.add_parser("assess")
    assess.add_argument("--input", type=Path, required=True)
    assess.add_argument("--phase", default="after_plan")
    assess.add_argument("--threshold", type=float, default=0.70)
    assess.add_argument("--project")
    assess.add_argument("--actor", default="spec-kit-aee")
    assess.add_argument("--no-ledger", action="store_true")
    assess.add_argument("--policy", action="store_true")
    assess.add_argument("--min-independent-sources", type=int, default=2)
    assess.add_argument("--contested-threshold", type=float, default=0.25)
    assess.add_argument("--reliability", type=Path)
    assess.add_argument("--reliability-alpha", type=float, default=0.5)

    challenge = sub.add_parser("challenge")
    challenge.add_argument("--input", type=Path, required=True)
    challenge.add_argument("--phase", default="after_plan")
    challenge.add_argument("--threshold", type=float, default=0.70)
    challenge.add_argument("--project")
    challenge.add_argument("--actor", default="spec-kit-aee")

    graph = sub.add_parser("graph")
    graph.add_argument("--input", type=Path, required=True)

    verify = sub.add_parser("verify")
    verify.add_argument("--ledger", type=Path)

    gate = sub.add_parser("gate")
    gate_source = gate.add_mutually_exclusive_group(required=True)
    gate_source.add_argument("--input", type=Path)
    gate_source.add_argument(
        "--latest",
        metavar="PHASE",
        help="gate the assessment named by the latest-<phase> pointer "
        "maintained by assess, instead of an explicit --input path",
    )
    gate.add_argument(
        "--require-lane1-pass",
        action="store_true",
        help="forward the engine's lane-1 requirement: exit 0 when "
        "lane 1 (machine verification) passes on its own facts, 1 "
        "when lane 1 is in the iterate family, and 2 when the "
        "engine blocks or refuses on integrity grounds. Without "
        "this flag the gate applies the headline outcome as before.",
    )

    gaps = sub.add_parser("gaps")
    gaps.add_argument("--matrix", type=Path, required=True)
    gaps.add_argument("--evidence", type=Path, required=True)
    gaps.add_argument("--output", type=Path)
    gaps.add_argument("--close")
    gaps.add_argument("--existing", type=Path)

    review = sub.add_parser("review")
    review.add_argument("--previous", type=Path, required=True)
    review.add_argument("--current", type=Path, required=True)
    review.add_argument("--materiality", type=float, default=0.05)
    review.add_argument("--limit", type=int)

    draft = sub.add_parser("draft-claims")
    draft.add_argument("--spec", type=Path, required=True)
    draft.add_argument("--output", type=Path)

    compose = sub.add_parser("compose")
    compose.add_argument("--phase", required=True)
    compose.add_argument(
        "--strategy", choices=["strict", "majority", "optimistic"], default="strict"
    )
    compose.add_argument("--output", type=Path)

    preflight = sub.add_parser("preflight")
    preflight.add_argument("--spec", type=Path, required=True)
    preflight.add_argument("--claims", type=Path)
    preflight.add_argument("--links-scope", type=Path)
    preflight.add_argument("--inventory", type=Path)
    preflight.add_argument("--discover", action="store_true")
    preflight.add_argument("--inventory-scope", type=Path)
    preflight.add_argument("--approval", type=Path, action="append", default=[])
    preflight.add_argument(
        "--authorization", type=Path, action="append", default=[]
    )
    preflight.add_argument("--code-revision")
    preflight.add_argument("--actor", default="spec-kit-aee")
    preflight.add_argument("--no-ledger", action="store_true")
    return root


def main(argv: list[str] | None = None) -> int:
    raw_argv = sys.argv[1:] if argv is None else list(argv)
    args = parser().parse_args(raw_argv)
    try:
        root = args.project_root.resolve(strict=True)
        _reject_symlink_chain(root, root)
        probe_timeout = min(30.0, args.timeout)
        executable = _find_aee()
        needs_composer = args.command == "compose"
        if not _in_runtime() and (
            not _engine_ready(executable, probe_timeout)
            or (needs_composer and not _jsonschema_importable())
        ):
            # An already provisioned runtime is used even when automatic
            # installation is disabled: the switch governs installing,
            # not using what is installed.
            python = _venv_python(RUNTIME_VENV)
            if _runtime_ready(python, probe_timeout):
                return _rerun_in_runtime(python, raw_argv)
            if _auto_install_enabled():
                python = _ensure_runtime(args.timeout)
                return _rerun_in_runtime(python, raw_argv)
        if executable is None:
            print(
                "refused: missing required 'aee' command. Install "
                f"{ENGINE_REQUIREMENT}{_auto_install_hint()}.",
                file=sys.stderr,
            )
            return 2
        _check_aee_version(executable, timeout=probe_timeout)
        if args.command == "assess":
            return _assess(executable, root, args)
        if args.command == "challenge":
            return _challenge(executable, root, args)
        if args.command == "graph":
            return _graph(executable, root, args)
        if args.command == "verify":
            return _verify(executable, root, args)
        if args.command == "gate":
            return _gate(executable, root, args)
        if args.command == "gaps":
            return _gaps(executable, root, args)
        if args.command == "review":
            return _review(executable, root, args)
        if args.command == "draft-claims":
            return _draft_claims(root, args)
        if args.command == "compose":
            return _compose(root, args)
        if args.command == "preflight":
            return _preflight(executable, root, args)
        raise AssertionError("unreachable")
    except (ValueError, TypeError, OSError) as exc:
        # Runner refusals and OS-level failures are errors (exit 2),
        # never scored verdicts, and never surface as tracebacks.
        print(f"refused: {exc}", file=sys.stderr)
        return 2


def _auto_install_enabled() -> bool:
    value = os.environ.get(AUTO_INSTALL_ENV, "1").strip().lower()
    return value not in {"0", "false", "no", "off"}


def _auto_install_hint() -> str:
    if _auto_install_enabled():
        return ""
    return f" (automatic installation is disabled by {AUTO_INSTALL_ENV})"


def _venv_bin(venv: Path) -> Path:
    return venv / ("Scripts" if os.name == "nt" else "bin")


def _venv_python(venv: Path) -> Path:
    return _venv_bin(venv) / ("python.exe" if os.name == "nt" else "python")


def _in_runtime() -> bool:
    """True when this process runs on the private runtime interpreter."""
    try:
        return Path(sys.prefix).resolve() == RUNTIME_VENV.resolve()
    except OSError:
        return False


def _find_aee() -> str | None:
    """The engine CLI: the runtime's own when running there, else PATH."""
    if _in_runtime():
        found = shutil.which("aee", path=str(_venv_bin(RUNTIME_VENV)))
        if found is not None:
            return found
    return shutil.which("aee")


def _engine_importable() -> bool:
    """True when this interpreter can import an in-range aee package."""
    try:
        if importlib.util.find_spec("aee") is None:
            return False
        version = importlib.metadata.version("applied-epistemic-engineering")
    except (ImportError, ValueError, importlib.metadata.PackageNotFoundError):
        return False
    parsed = _parse_aee_version(version)
    return parsed is not None and _aee_version_satisfies(parsed)


def _jsonschema_importable() -> bool:
    """True when this interpreter can import jsonschema >= 4.0."""
    try:
        if importlib.util.find_spec("jsonschema") is None:
            return False
        version = importlib.metadata.version("jsonschema")
    except (ImportError, ValueError, importlib.metadata.PackageNotFoundError):
        return False
    parsed = _parse_aee_version(version)
    return parsed is not None and parsed >= _JSONSCHEMA_VERSION_MIN


# Run on the runtime interpreter: imports what the runner and the
# evaluator composer actually load there, and checks both versions.
_RUNTIME_PROBE = f"""
import importlib.metadata as m, re, sys
def v(dist):
    return tuple(int(p) for p in re.match(r"(\\d+)\\.(\\d+)\\.(\\d+)", m.version(dist)).groups())
try:
    import aee.ledger, jsonschema
    ok = {_AEE_VERSION_MIN} <= v("applied-epistemic-engineering") < {_AEE_VERSION_MAX}
    ok = ok and v("jsonschema") >= {_JSONSCHEMA_VERSION_MIN}
except Exception:
    ok = False
sys.exit(0 if ok else 1)
"""


def _runtime_ready(python: Path, timeout: float) -> bool:
    """True when the runtime's CLI and its interpreter's packages are in range.

    Checking only the CLI would trust an environment whose package
    files were damaged while the console script still answers
    --version; the probe imports the modules for real.
    """
    executable = shutil.which("aee", path=str(_venv_bin(RUNTIME_VENV)))
    if not python.is_file() or executable is None:
        return False
    try:
        _check_aee_version(executable, timeout=timeout)
        probe = subprocess.run(
            [str(python), "-c", _RUNTIME_PROBE],
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (ValueError, OSError, subprocess.SubprocessError):
        return False
    return probe.returncode == 0


def _engine_ready(executable: str | None, timeout: float) -> bool:
    """True when both the CLI and the importable package are in range."""
    if executable is None or not _engine_importable():
        return False
    try:
        _check_aee_version(executable, timeout=timeout)
    except ValueError:
        return False
    return True


def _run_setup_step(command: list[str], timeout: float, what: str) -> None:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"{what} timed out after {timeout:g} seconds") from exc
    except OSError as exc:
        raise ValueError(f"{what} could not start: {exc}") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()[-2000:]
        raise ValueError(f"{what} failed (exit {completed.returncode}): {detail}")


def _ensure_runtime(timeout: float) -> Path:
    """Create or repair the private engine environment; return its python.

    Raises ValueError (exit 2 through main) naming the manual install
    when the environment cannot be built, e.g. without network access
    or without the interpreter's venv/ensurepip support.
    """
    python = _venv_python(RUNTIME_VENV)
    probe_timeout = min(30.0, timeout)
    if _runtime_ready(python, probe_timeout):
        return python
    # Missing, out of range, or damaged: (re)build from scratch. --clear
    # empties an existing environment first, so a broken interpreter or
    # package tree is replaced rather than patched.
    shown = RUNTIME_VENV.relative_to(_EXTENSION_DIR.parent).as_posix()
    print(
        f"note: installing {ENGINE_REQUIREMENT} and {COMPOSER_REQUIREMENT} "
        f"into the AEE runtime environment .../{shown} (set "
        f"{AUTO_INSTALL_ENV}=0 to disable automatic installation)",
        file=sys.stderr,
    )
    manual = (
        f"; install {ENGINE_REQUIREMENT} (and {COMPOSER_REQUIREMENT} for "
        f"compose) into the Python that runs this script instead, or set "
        f"{AUTO_INSTALL_ENV}=0"
    )
    try:
        RUNTIME_VENV.parent.mkdir(parents=True, exist_ok=True)
        ignore = RUNTIME_VENV.parent / ".gitignore"
        if not ignore.exists():
            ignore.write_text("# AEE runtime environment; generated.\n*\n", encoding="utf-8")
        _run_setup_step(
            [sys.executable, "-m", "venv", "--clear", str(RUNTIME_VENV)],
            timeout,
            "creating the AEE runtime environment",
        )
        _run_setup_step(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--no-input",
                "--quiet",
                ENGINE_REQUIREMENT,
                COMPOSER_REQUIREMENT,
            ],
            timeout,
            f"installing {ENGINE_REQUIREMENT}",
        )
    except (ValueError, OSError) as exc:
        raise ValueError(f"{exc}{manual}") from exc
    if not _runtime_ready(python, probe_timeout):
        raise ValueError(
            f"the rebuilt AEE runtime environment does not provide an "
            f"importable, in-range {ENGINE_REQUIREMENT} with its 'aee' "
            f"command and {COMPOSER_REQUIREMENT}{manual}"
        )
    return python


def _rerun_in_runtime(python: Path, argv: list[str]) -> int:
    """Run this same invocation on the runtime interpreter."""
    try:
        return subprocess.run(
            [str(python), str(Path(__file__).resolve()), *argv], check=False
        ).returncode
    except OSError as exc:
        raise ValueError(f"could not start the AEE runtime interpreter: {exc}") from exc


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args: object) -> None:
        pass


def _download_evaluator_archive(target: Path, timeout: float) -> None:
    """Download the pinned evaluator archive and verify its SHA-256."""
    try:
        with urllib.request.urlopen(EVALUATOR_ARCHIVE_URL, timeout=timeout) as response:
            data = response.read(_EVALUATOR_ARCHIVE_MAX_BYTES + 1)
    except OSError as exc:
        raise ValueError(f"could not download {EVALUATOR_ARCHIVE_URL}: {exc}") from exc
    if len(data) > _EVALUATOR_ARCHIVE_MAX_BYTES:
        raise ValueError(f"{EVALUATOR_ARCHIVE_URL} exceeds the expected archive size")
    digest = hashlib.sha256(data).hexdigest()
    if digest != EVALUATOR_ARCHIVE_SHA256:
        raise ValueError(
            f"{EVALUATOR_ARCHIVE_URL} has SHA-256 {digest}, expected "
            f"{EVALUATOR_ARCHIVE_SHA256}; refusing to install it"
        )
    # The digest above proves the download; the write itself goes
    # through the verified writer (fleet standard, 2026-10-28) so a
    # torn archive on disk cannot be installed as genuine.
    write_bytes_verified(target, data)


def _install_evaluator_extension(root: Path, timeout: float) -> None:
    """Install the required evaluator companion into the project.

    Raises ValueError (exit 2 through main) with the manual command
    when Spec Kit is unavailable or the install does not complete.
    """
    manual = f"; install it manually: {_EVALUATOR_INSTALL_COMMAND}"
    specify = shutil.which("specify")
    if specify is None:
        raise ValueError(
            "the spec-kit-evaluator extension is required for assess but "
            "is not installed, and the 'specify' command needed to "
            f"install it is not on PATH{manual}"
        )
    print(
        "note: installing the required spec-kit-evaluator extension from "
        f"{EVALUATOR_ARCHIVE_URL} (set {AUTO_INSTALL_ENV}=0 to disable "
        "automatic installation)",
        file=sys.stderr,
    )
    with tempfile.TemporaryDirectory(prefix="aee-evaluator-") as directory:
        archive = Path(directory) / "spec-kit-evaluator.zip"
        try:
            _download_evaluator_archive(archive, timeout)
        except ValueError as exc:
            raise ValueError(f"{exc}{manual}") from exc
        handler = functools.partial(_QuietHandler, directory=directory)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}/{archive.name}"
        try:
            # `--from` asks for confirmation; the source was verified above.
            # The extension directory is absent (the only case this runs),
            # so --force overwrites nothing on disk; it clears a stale
            # registry entry left by a manually deleted directory, which
            # Spec Kit would otherwise report as "already installed".
            completed = subprocess.run(
                [specify, "extension", "add", "evaluator", "--from", url, "--force"],
                cwd=root,
                input="y\n",
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
                env={**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"},
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(f"could not run 'specify extension add': {exc}{manual}") from exc
        finally:
            server.shutdown()
            server.server_close()
    if completed.returncode != 0 or not (root / ".specify" / "extensions" / "evaluator").is_dir():
        detail = (completed.stdout + completed.stderr).strip()[-2000:]
        raise ValueError(
            "installing the required spec-kit-evaluator extension failed "
            f"(exit {completed.returncode}): {detail}{manual}"
        )


def _ensure_evaluator(root: Path, timeout: float) -> bool:
    """Install the evaluator companion when missing; return its presence.

    The install goes through Spec Kit itself, so the presence sample
    still reflects a real installation (RT3-04).
    """
    evaluator_dir = root / ".specify" / "extensions" / "evaluator"
    if not evaluator_dir.is_dir() and _auto_install_enabled():
        _install_evaluator_extension(root, timeout)
    return evaluator_dir.is_dir()


def _compose(root: Path, args: argparse.Namespace) -> int:
    """Run the evaluator's own Python composer on this interpreter.

    The rendered speckit.evaluator.compose command runs whichever
    composer variant the project's script type selects: Bash needs
    `jq`, and Python needs jsonschema in the project's or PATH's
    interpreter, which the runner must not modify. Here the composer
    runs on the runner's interpreter, which main() has already made
    the runtime environment (carrying COMPOSER_REQUIREMENT) when this
    one lacks it. The composer's output and exit code pass through
    unchanged; the composition logic stays the evaluator's.
    """
    if not _ensure_evaluator(root, args.timeout):
        raise ValueError(
            "compose needs the spec-kit-evaluator extension, which is not "
            f"installed in this project; install it: {_EVALUATOR_INSTALL_COMMAND}"
            f"{_auto_install_hint()}"
        )
    if not _jsonschema_importable():
        raise ValueError(
            f"compose needs {COMPOSER_REQUIREMENT} importable by this Python "
            f"({sys.executable}); install it there{_auto_install_hint()}"
        )
    composer = _safe_existing(
        root, Path(".specify/extensions/evaluator/scripts/python/compose_results.py")
    )
    results_rel = Path(".specify/extensions/evaluator/results")
    if not (root / results_rel).is_dir():
        raise ValueError(
            f"no evaluator results to compose ({results_rel.as_posix()} not "
            "found); run assess or another evaluator first"
        )
    results = _safe_dir(root, results_rel)
    command = [
        sys.executable,
        str(composer),
        "--results-dir",
        str(results),
        "--phase",
        _safe_segment(args.phase),
        "--strategy",
        args.strategy,
    ]
    if args.output:
        command.extend(["--output", str(_safe_output(root, args.output))])
    return _run_engine(command, args.timeout).returncode


def _parse_aee_version(text: str) -> tuple[int, int, int] | None:
    match = _VERSION_PATTERN.search(text)
    if match is None:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def _aee_version_satisfies(version: tuple[int, int, int]) -> bool:
    return _AEE_VERSION_MIN <= version < _AEE_VERSION_MAX


def _check_aee_version(executable: str, timeout: float = 30.0) -> None:
    """Refuse to run against an engine outside the declared range."""
    try:
        completed = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"could not run 'aee --version' to verify the engine version "
            f"(required {REQUIRED_AEE_VERSION}): {exc}"
        ) from exc
    version = _parse_aee_version(f"{completed.stdout}\n{completed.stderr}")
    if completed.returncode != 0 or version is None:
        raise ValueError(
            "could not determine the installed aee version from "
            f"'aee --version' (required {REQUIRED_AEE_VERSION}); "
            "reinstall applied-epistemic-engineering"
            f"{REQUIRED_AEE_VERSION}."
        )
    if not _aee_version_satisfies(version):
        found = ".".join(str(part) for part in version)
        raise ValueError(
            f"aee version {found} does not satisfy the required range "
            f"{REQUIRED_AEE_VERSION} declared in extension.yml; install "
            f"applied-epistemic-engineering{REQUIRED_AEE_VERSION}."
        )


class _EngineTimeout(ValueError):
    """An engine subprocess exceeded its timeout and was killed.

    A ValueError subclass so the passthrough subcommands surface it
    through main()'s clean-refusal path (exit 2, no traceback); the
    JSON-summary subcommands catch it themselves to print their
    timed-out summary shape (RT3-11).
    """

    def __init__(self, timeout: float) -> None:
        super().__init__(
            f"aee subprocess timed out after {timeout:g} seconds and "
            "was killed; re-run with a larger --timeout if the engine "
            "was making progress"
        )
        self.timeout = timeout


def _run_engine(
    command: list[str], timeout: float, **kwargs: object
) -> subprocess.CompletedProcess:
    """Run the engine under a hard timeout (RT3-11).

    subprocess.run kills the child before raising TimeoutExpired, so
    converting it here is enough — no engine process is left running.
    """
    try:
        return subprocess.run(command, timeout=timeout, check=False, **kwargs)
    except subprocess.TimeoutExpired as exc:
        raise _EngineTimeout(timeout) from exc
    except OSError as exc:
        raise ValueError(f"could not run the aee engine: {exc}") from exc


def _unique_stamp() -> str:
    """Collision-proof filename stamp (RT3-08).

    Second-resolution stamps let two distinct runs in the same second
    share one filename — the ledger then attested content the disk no
    longer held. The stamp keeps the sortable UTC second prefix and
    adds microseconds plus a random component, so distinct runs never
    collide even within one microsecond.
    """
    now = datetime.now(UTC)
    return now.strftime("%Y%m%dT%H%M%S") + f"{now.microsecond:06d}-{secrets.token_hex(3)}Z"


def _extension_version() -> str | None:
    """This extension's version, read from its own extension.yml.

    The runner lives at scripts/python/run_aee.py inside the installed
    extension, so the manifest is two levels up. The manifest is
    parsed with a narrow pattern (the runner is dependency-free and
    does not load YAML). Returns None when the version cannot be
    determined — callers then stamp nothing rather than fabricating.
    """
    manifest = Path(__file__).resolve().parents[2] / "extension.yml"
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r"(?m)^extension:\s*\n(?:.*\n)*?  version:\s*'?(\d+\.\d+\.\d+)", text)
    if match is None:
        match = re.search(r"(?m)^  version:\s*'?(\d+\.\d+\.\d+)", text)
    return match.group(1) if match else None


class _AssessmentView:
    """Minimal to_dict() shim so the engine ledger can hash a dict."""

    def __init__(self, value: dict) -> None:
        self._value = value

    def to_dict(self) -> dict:
        return self._value


def _load_hash_chain_ledger() -> object:
    """Import the engine's HashChainLedger class or refuse cleanly."""
    try:
        from aee.ledger import HashChainLedger
    except ImportError as exc:
        raise ValueError(
            "the aee engine package is not importable by this Python "
            "interpreter; the runner stamps and ledgers assessments "
            "through aee.ledger (the pip install of "
            "applied-epistemic-engineering provides the CLI and the "
            f"package together): {exc}"
        ) from exc
    return HashChainLedger


def _draft_claims(root: Path, args: argparse.Namespace) -> int:
    candidate = args.spec if args.spec.is_absolute() else root / args.spec
    if candidate.is_dir():
        spec_file = _safe_existing(root, args.spec / "spec.md")
        spec_dir = spec_file.parent
    else:
        spec_file = _safe_existing(root, args.spec)
        spec_dir = spec_file.parent
    if args.output:
        output = _safe_output(root, args.output)
    else:
        output = _safe_output(root, spec_dir.relative_to(root) / "aee-claims.json")
    if output.resolve(strict=False) == spec_file.resolve(strict=False):
        raise ValueError("draft output must not overwrite the source spec")
    try:
        from aee.extract import TODO_FALSIFIER, draft_claims_from_spec, dump_claims
    except ImportError as exc:
        raise ValueError(
            "draft-claims requires the engine drafting helper "
            "aee.extract.draft_claims_from_spec, which this Python "
            "interpreter cannot import; drafting ships in engine builds "
            "after 1.4.0 — install a current "
            f"applied-epistemic-engineering{REQUIRED_AEE_VERSION} build: {exc}"
        ) from exc
    spec_text = spec_file.read_text(encoding="utf-8")
    source_name = spec_file.relative_to(root).as_posix()
    claims = draft_claims_from_spec(spec_text, source_name=source_name)
    if not claims:
        raise ValueError(
            f"no requirements found in {source_name}; nothing to draft "
            "(the helper recognises FR-/US- references, user-story "
            "headings, and acceptance-criteria bullets)"
        )
    # The helper's output is written verbatim: the runner never edits
    # a draft's status, evidence, falsifiers, or dependencies (FR-2.2).
    bundle_text = dump_claims(claims)
    bundle = json.loads(bundle_text)
    drafted = bundle.get("claims", [])
    before = _snapshot(output)
    # Verified write (fleet standard, 2026-10-28): the claims bundle
    # is a durable record; failure raises and fails the run closed.
    write_text_verified(
        output,
        bundle_text if bundle_text.endswith("\n") else bundle_text + "\n",
    )
    todo_count = sum(
        1
        for claim in drafted
        if any(
            TODO_FALSIFIER in str(test)
            for test in claim.get("falsification_tests", [])
        )
    )
    proposals = [
        {
            "claim_id": claim.get("id"),
            "depends_on": claim.get("depends_on", []),
            "proposed_from": claim.get("metadata", {}).get(
                "depends_on_proposed_from", []
            ),
        }
        for claim in drafted
        if claim.get("depends_on")
    ]
    print(
        json.dumps(
            {
                "draft_claims": _rel_or_none(root, output, before),
                "spec": source_name,
                "claim_count": len(drafted),
                "todo_falsifier_count": todo_count,
                "depends_on_proposals": proposals,
                "aee_exit_code": 0,
                "ok": True,
            },
            indent=2,
        )
    )
    return 0


def _stamp_and_ledger(
    assessment: Path,
    ledger: Path | None,
    actor: str,
    ledger_class: object | None,
) -> tuple[str | None, dict | None]:
    """Stamp extension_version, then (optionally) ledger + verify.

    The stamp is applied to the assessment dict BEFORE the ledger
    append hashes it, so the ledger records exactly the file the
    runner names (FR-4.2 / FR-8.2). Returns (extension_version,
    ledger_verification) — both None-valued honestly when absent.
    """
    try:
        value = json.loads(assessment.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"could not stamp the assessment {assessment}: {exc}") from exc
    if not isinstance(value, dict):
        raise TypeError(f"assessment {assessment} is not a JSON object; cannot stamp it")
    metadata = value.setdefault("metadata", {})
    version = _extension_version()
    if version is not None:
        metadata["extension_version"] = version
    if ledger is not None:
        metadata["ledger"] = {"mode": "custom", "path": ledger.as_posix()}
    # Verified write (fleet standard, 2026-10-28): the stamp lands
    # before the ledger append reads the assessment back; a torn
    # stamp would poison the chain, so failure fails closed here.
    write_text_verified(assessment, json.dumps(value, indent=2) + "\n")
    verification: dict | None = None
    if ledger is not None:
        assert ledger_class is not None
        chain = ledger_class(ledger)  # type: ignore[operator]
        try:
            chain.append_assessment(_AssessmentView(value), actor=actor)
            result = chain.verify()
        except (ValueError, KeyError, TypeError, OSError) as exc:
            raise ValueError(
                f"could not append/verify the assessment in ledger {ledger}: {exc}"
            ) from exc
        verification = {
            "valid": result.valid,
            "entries": result.entries,
            "head_hash": result.head_hash,
            "errors": list(result.errors),
        }
    return version, verification


_NO_LEDGER_SUPPORT: dict[str, bool] = {}


def _assess_supports_no_ledger(executable: str, timeout: float = 30.0) -> bool:
    """True when `aee assess --help` advertises --no-ledger.

    Capability-probed (cached per executable) instead of assumed from
    the version: engines that ledger by default need the opt-out,
    engines that ledger only on --ledger reject the unknown flag.
    A failed probe means "not advertised" — the safe default.
    """
    if executable not in _NO_LEDGER_SUPPORT:
        try:
            completed = subprocess.run(
                [executable, "assess", "--help"],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            _NO_LEDGER_SUPPORT[executable] = "--no-ledger" in completed.stdout
        except (OSError, subprocess.SubprocessError):
            _NO_LEDGER_SUPPORT[executable] = False
    return _NO_LEDGER_SUPPORT[executable]


_LENIENT_SUPPORT: dict[tuple[str, str], bool] = {}


def _supports_lenient(executable: str, subcommand: str, timeout: float = 30.0) -> bool:
    """True when `aee <subcommand> --help` advertises --lenient.

    The runner drives the engine's recorded compatibility mode
    (Spec 002 FR-1.3) for project claim bundles: bundles written
    before the Spec 004 stage vocabulary lack the `stage` field,
    and strict loading refuses them outright. Lenient loading
    defaults the stage to `created` ON THE RECORD (the assessment
    metadata carries `loading_mode` and `stage_defaults`), so the
    transition stays honest instead of becoming a hard refusal of
    every pre-realignment project. Capability-probed per
    subcommand, like --no-ledger: engines without the flag (the
    released 1.4.0 `challenge` has none) are invoked without it.
    """
    key = (executable, subcommand)
    if key not in _LENIENT_SUPPORT:
        try:
            completed = subprocess.run(
                [executable, subcommand, "--help"],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            _LENIENT_SUPPORT[key] = "--lenient" in completed.stdout
        except (OSError, subprocess.SubprocessError):
            _LENIENT_SUPPORT[key] = False
    return _LENIENT_SUPPORT[key]


_LINKS_CHECK_SUPPORT: dict[str, bool] = {}


def _supports_links_check(executable: str, timeout: float = 30.0) -> bool:
    """True when `aee links check --help` answers (the Spec 010 surface).

    Capability-probed like --lenient, not assumed from the version:
    an in-range version string alone does not prove the surface is
    present, so the probe decides. A failed probe
    means "not advertised" — the safe default (OD-PF-2).
    """
    if executable not in _LINKS_CHECK_SUPPORT:
        try:
            completed = subprocess.run(
                [executable, "links", "check", "--help"],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            _LINKS_CHECK_SUPPORT[executable] = completed.returncode == 0
        except (OSError, subprocess.SubprocessError):
            _LINKS_CHECK_SUPPORT[executable] = False
    return _LINKS_CHECK_SUPPORT[executable]


def _snapshot(path: Path) -> tuple[int, int] | None:
    """(size, mtime_ns) for an existing file, else None."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return (stat.st_size, stat.st_mtime_ns)


def _written(path: Path, before: tuple[int, int] | None) -> bool:
    """True when the file exists now and was (re)written since `before`."""
    after = _snapshot(path)
    return after is not None and after != before


def _rel_or_none(root: Path, path: Path, before: tuple[int, int] | None) -> str | None:
    """Project-relative path when the file was written, else None.

    The runner only ever names files the engine actually wrote during
    this invocation; a pre-existing or never-created file is reported
    as null instead of a phantom path.
    """
    if not _written(path, before):
        return None
    return path.relative_to(root).as_posix()


def _gate(executable: str, root: Path, args: argparse.Namespace) -> int:
    if args.latest is not None:
        value = _resolve_latest(root, args.latest)
    else:
        value = _safe_existing(root, args.input)
    command = [executable, "gate", "--input", str(value)]
    if getattr(args, "require_lane1_pass", False):
        # Forwarded unchanged (Spec 006 LO-02): the engine's exit
        # code is the verdict — 0 lane-1 pass, 1 lane-1 iterate
        # family, 2 block or integrity refusal. The flag is never
        # dropped silently: an engine that does not offer it errors
        # (exit 2) instead of running a plain headline gate.
        command.append("--require-lane1-pass")
    return _run_engine(command, args.timeout).returncode


def _resolve_latest(root: Path, phase_arg: str) -> Path:
    """Resolve the latest-<phase> pointer written by assess (RT3-13).

    Refuses (ValueError -> exit 2) when no pointer exists for the
    phase, when the pointer is malformed, or when the assessment it
    names is gone; the resolved assessment's age is noted on stderr
    so a stale gate is visible to the operator.
    """
    phase = _safe_segment(phase_arg)
    pointer = _safe_existing(
        root, Path(f".specify/extensions/aee/assessments/latest-{phase}.json")
    )
    try:
        record = json.loads(pointer.read_text(encoding="utf-8"))
        target_rel = record["assessment"]
        written_at = record.get("written_at", "unknown time")
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"latest pointer {pointer} is malformed: {exc}") from exc
    target = _safe_existing(root, Path(str(target_rel)))
    age_note = ""
    try:
        written = datetime.fromisoformat(str(written_at))
        age = datetime.now(UTC) - written
        age_note = f", age {int(age.total_seconds())}s"
    except ValueError:
        pass
    print(
        f"note: --latest {phase} resolved to {target.relative_to(root).as_posix()} "
        f"(written {written_at}{age_note})",
        file=sys.stderr,
    )
    return target


def _review(executable: str, root: Path, args: argparse.Namespace) -> int:
    previous = _safe_existing(root, args.previous)
    current = _safe_existing(root, args.current)
    command = [
        executable,
        "review",
        "--previous",
        str(previous),
        "--current",
        str(current),
        "--materiality",
        str(args.materiality),
    ]
    if args.limit is not None:
        command.extend(["--limit", str(args.limit)])
    return _run_engine(command, args.timeout).returncode


def _check_evidence_tree(root: Path, evidence: Path) -> None:
    """Refuse symlinked or out-of-root evidence contents (RT3-05).

    _safe_dir validates the evidence directory chain itself, but the
    engine discovers evidence by walking the tree and following file
    symlinks — a symlinked file inside a valid directory smuggled
    out-of-root data into the gap register. This pre-flight walks the
    whole tree before the engine runs and refuses any symlink and any
    entry resolving outside the project root, naming the offenders.
    """
    offenders: list[str] = []
    for dirpath, dirnames, filenames in os.walk(evidence, followlinks=False):
        for name in (*dirnames, *filenames):
            entry = Path(dirpath) / name
            shown = entry.relative_to(root).as_posix()
            if entry.is_symlink():
                offenders.append(f"{shown} (symlink)")
                continue
            try:
                entry.resolve(strict=True).relative_to(root)
            except (OSError, ValueError):
                offenders.append(f"{shown} (escapes project root)")
    if offenders:
        raise ValueError(
            "evidence tree contains entries the runner refuses to let "
            "the engine read: " + "; ".join(sorted(offenders))
        )


def _gaps(executable: str, root: Path, args: argparse.Namespace) -> int:
    matrix = _safe_existing(root, args.matrix)
    evidence = _safe_dir(root, args.evidence)
    _check_evidence_tree(root, evidence)
    command = [
        executable,
        "gaps",
        "--matrix",
        str(matrix),
        "--evidence",
        str(evidence),
    ]
    if args.close:
        command.extend(["--close", args.close])
    if args.existing:
        existing = _safe_existing(root, args.existing)
        command.extend(["--existing", str(existing)])
    output: Path | None = None
    before: tuple[int, int] | None = None
    if args.output:
        if args.close:
            # In --close mode the engine updates an existing register;
            # refuse a mistyped target here instead of surfacing an
            # engine error for a file that was never a register.
            _safe_existing(root, args.output)
        output = _safe_output(root, args.output)
        before = _snapshot(output)
        command.extend(["--output", str(output)])
    if output is None:
        return _run_engine(command, args.timeout).returncode
    # With --output the engine's stdout chatter goes to stderr so the
    # runner's stdout stays a single machine-parseable JSON document.
    try:
        completed = _run_engine(
            command, args.timeout, capture_output=True, text=True
        )
    except _EngineTimeout as exc:
        print(f"refused: {exc}", file=sys.stderr)
        print(
            json.dumps(
                {
                    "gaps": None,
                    "aee_exit_code": None,
                    "timed_out": True,
                    "ok": False,
                },
                indent=2,
            )
        )
        return 2
    if completed.stdout:
        print(completed.stdout, file=sys.stderr, end="")
    if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="")
    gaps_rel = _rel_or_none(root, output, before)
    print(
        json.dumps(
            {
                "gaps": gaps_rel,
                "aee_exit_code": completed.returncode,
                "timed_out": False,
                "ok": completed.returncode == 0 and gaps_rel is not None,
            },
            indent=2,
        )
    )
    return completed.returncode


def _assess(executable: str, root: Path, args: argparse.Namespace) -> int:
    source = _safe_existing(root, args.input)
    # Sample evaluator-extension presence BEFORE creating outputs: the
    # runner itself creates .specify/extensions/evaluator/results/ for
    # the engine-produced contract result, so checking afterwards
    # would always report a phantom installation (RT3-04).
    evaluator_extension_present = _ensure_evaluator(root, args.timeout)
    if not evaluator_extension_present:
        # Spec 005 (ER-01): the evaluator extension is a required
        # companion, not an optional extra. Refuse here — after the
        # presence sample, before any output path is created and
        # before the engine runs — so a refused assess writes nothing.
        raise ValueError(
            "the spec-kit-evaluator extension is required for assess "
            "but is not installed in this project "
            "(.specify/extensions/evaluator/ not found). AEE is one "
            "evaluator among many by design: the result assess "
            "produces is written for the common evaluator, and "
            "composing it with other evaluators' results through "
            "that extension is part of the standard flow, so every "
            "evaluator's output is handled the same way. Install the "
            f"pair together: {_EVALUATOR_INSTALL_COMMAND}"
            f"{_auto_install_hint()}, then re-run assess."
        )
    stamp = _unique_stamp()
    phase = _safe_segment(args.phase)
    assessment = _safe_output(
        root, Path(f".specify/extensions/aee/assessments/aee-{phase}-{stamp}.json")
    )
    evaluator = _safe_output(
        root, Path(f".specify/extensions/evaluator/results/aee-{phase}-{stamp}.json")
    )
    command = [
        executable,
        "assess",
        "--input",
        str(source),
        "--project",
        args.project or root.name,
        "--phase",
        phase,
        "--threshold",
        str(args.threshold),
        "--output",
        str(assessment),
        "--evaluator-output",
        str(evaluator),
        "--artifact",
        source.relative_to(root).as_posix(),
        "--actor",
        args.actor,
    ]
    if _supports_lenient(executable, "assess", timeout=min(30.0, args.timeout)):
        command.append("--lenient")
    if args.policy:
        command.extend([
            "--policy",
            "--min-independent-sources",
            str(args.min_independent_sources),
            "--contested-threshold",
            str(args.contested_threshold),
        ])
    if args.reliability:
        table = _safe_existing(root, args.reliability)
        command.extend([
            "--reliability",
            str(table),
            "--reliability-alpha",
            str(args.reliability_alpha),
        ])
    ledger: Path | None = None
    ledger_class: object | None = None
    if not args.no_ledger:
        ledger = _safe_output(
            root, Path(".specify/extensions/aee/ledger/epistemic-ledger.jsonl")
        )
        # The runner ledgers the STAMPED assessment itself (see the
        # module docstring): the engine is told --no-ledger so its own
        # append cannot record an unstamped hash, and _load failures
        # refuse here, before the engine runs.
        ledger_class = _load_hash_chain_ledger()
    # The runner disables engine-side ledgering so its own append can
    # record the STAMPED assessment: with ledgering requested, the
    # runner appends after stamping; without it, the engine's
    # disabled-ledger echo is the truth. --no-ledger exists only on
    # engines that ledger by default (post-1.4.0); the released 1.4.0
    # CLI ledgers only on an explicit --ledger, so the flag is passed
    # only when the installed CLI advertises it.
    if _assess_supports_no_ledger(executable, timeout=min(30.0, args.timeout)):
        command.append("--no-ledger")
    before = {
        "assessment": _snapshot(assessment),
        "evaluator": _snapshot(evaluator),
        "ledger": _snapshot(ledger) if ledger else None,
    }
    # The Evaluator Contract result named below is produced by the
    # engine itself (--evaluator-output); composing it with other
    # evaluators' results is the spec-kit-evaluator extension's work,
    # whose presence the pre-flight above has already enforced. The
    # JSON still reports evaluator_extension_present so consumers can
    # see the pair is installed.
    try:
        completed = _run_engine(command, args.timeout)
        returncode: int | None = completed.returncode
        timed_out = False
    except _EngineTimeout as exc:
        # A timed-out run is refused as a whole (RT3-11): no stamp, no
        # ledger append, no named outputs — even if the engine managed
        # a partial write before it was killed.
        print(f"refused: {exc}", file=sys.stderr)
        returncode = None
        timed_out = True
    assessment_rel = (
        None if timed_out else _rel_or_none(root, assessment, before["assessment"])
    )
    extension_version: str | None = None
    ledger_verification: dict | None = None
    latest_rel: str | None = None
    verdict_display: dict | None = None
    if assessment_rel is not None:
        extension_version, ledger_verification = _stamp_and_ledger(
            assessment, ledger, args.actor, ledger_class
        )
        latest_rel = _write_latest_pointer(root, phase, assessment_rel)
        verdict_display = _verdict_display(assessment)
    print(
        json.dumps(
            {
                "assessment": assessment_rel,
                "verdict_display": verdict_display,
                "lane_pair": (
                    verdict_display.get("lane_pair") if verdict_display else None
                ),
                "evaluator_result": (
                    None
                    if timed_out
                    else _rel_or_none(root, evaluator, before["evaluator"])
                ),
                "evaluator_extension_present": evaluator_extension_present,
                "extension_version": extension_version,
                "ledger": (
                    _rel_or_none(root, ledger, before["ledger"])
                    if ledger and not timed_out
                    else None
                ),
                "ledger_verification": ledger_verification,
                "latest_pointer": latest_rel,
                "aee_exit_code": returncode,
                "timed_out": timed_out,
                "ok": returncode in (0, 1),
            },
            indent=2,
        )
    )
    return 2 if timed_out else returncode


def _verdict_display(assessment_path: Path) -> dict | None:
    """The realigned verdict display (Spec 004 P5-E2): the stamped
    assessment's own verdict vocabulary, copied for the runner's
    JSON so a consumer of the runner sees exactly what the bare CLI
    reports on the same bundle - the stage-capped
    `reported_statuses`, the `stage_caps` records, the lane pair
    (lane 1 machine verification, lane 2 human acceptance), and the
    `not_understood` residual-unknowns statement that must render
    with every verdict (R5.3/R6.3). The runner computes nothing
    here: every value is the engine's. A record lacking the fields
    (pre-realignment) yields None, never fabricated values.
    """
    try:
        value = json.loads(assessment_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(value, dict) or "reported_statuses" not in value:
        return None
    lanes = value.get("lanes") if isinstance(value.get("lanes"), dict) else {}
    return {
        "outcome": value.get("outcome"),
        "methodology_version": value.get("methodology_version"),
        "reported_statuses": value.get("reported_statuses"),
        "stage_caps": value.get("stage_caps"),
        "lanes": {
            "lane_1": lanes.get("lane_1"),
            "lane_2": lanes.get("lane_2"),
        },
        "lane_pair": _lane_pair(value),
        "not_understood": value.get("not_understood"),
    }


def _lane_fact(lane: dict, name: str) -> object:
    """One lane fact, read from the lane record or its bundle.

    Engine assessments carry the facts at the top of each lane
    record; some shapes nest them under ``bundle``. Both are the
    engine's own record — the runner only reads them.
    """
    if name in lane:
        return lane[name]
    bundle = lane.get("bundle")
    if isinstance(bundle, dict):
        return bundle.get(name)
    return None


def _lane_count(lane: dict, name: str) -> int | None:
    value = _lane_fact(lane, name)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


# The display word for each basis type the engine stores on a
# recorded act (Spec 006, engine A4): the stored type, shown as
# itself — a stored "test-verdict" displays as a test verdict and
# a stored "human-act" as a human act. The runner never re-derives
# a stored type.
_BASIS_TYPE_DISPLAY = {
    "test-verdict": "test verdict",
    "human-act": "human act",
}

# Fallback classification for a stage event the engine stored no
# basis type for (records written before the engine stored one):
# stages the engine treats as human acts — advancing to `explained`
# requires a named human's exposition, and advancing to `accepted`
# or `digested` on a human act requires the recorder to resolve to
# a person in the project's identity registry (the engine refuses
# otherwise). A `checked` event recorded by `aee` itself is the
# other kind of basis: a test verdict — the frozen requirement
# tests passed and the tool recorded the result. Any other recorded
# act was recorded by a named person, so it is a human act on its
# face.
_HUMAN_ACT_STAGES = frozenset({"explained", "accepted", "digested"})


def _stored_stage_acts(claim: dict) -> list[dict]:
    """The recorded stage acts the engine stored on the claim
    (`metadata.recorded_acts`), each carrying its explicit basis
    type. Only the stage acts are returned — the lane pair's basis
    display is built from the claim's stage advances, and these are
    the stored records of those same acts."""
    metadata = claim.get("metadata")
    if not isinstance(metadata, dict):
        return []
    recorded = metadata.get("recorded_acts")
    if not isinstance(recorded, list):
        return []
    return [
        act
        for act in recorded
        if isinstance(act, dict) and act.get("kind") == "stage"
    ]


def _match_stored_act(stored: list[dict], event: dict) -> dict | None:
    """The stored act recording this stage event, if one is stored:
    same stage advanced to, same recorder, same date, same stated
    basis — the engine writes the act and the event from the same
    values, so all four agree on a real record."""
    for act in stored:
        if (
            act.get("to_stage") == event.get("kind")
            and act.get("author") == event.get("author")
            and act.get("date") == event.get("date")
            and act.get("basis") == event.get("basis")
        ):
            return act
    return None


def _acceptance_basis(value: dict) -> dict | None:
    """The basis each recorded acceptance act stands on (Spec 006
    amendment, autonomous-execution doctrine v2).

    Acceptance is not presented as a human act by default. In the
    normal path, acceptance is the frozen requirement tests passing,
    recorded as a checking event; human acts are the reserved cases
    (an explanation, an acceptance, a digestion a person records).
    The engine stores every recorded act on the claim itself —
    `metadata.recorded_acts`, each with the stage advanced to, who
    recorded it, the stated reason, and the act's explicit basis
    type (`human-act` or `test-verdict`) — alongside the claim's
    `stage_events`, so the pair shows that basis alongside the
    lanes whenever the assessment records one:

        acceptance basis: 1 test verdict(s), 1 human act(s)

    A stored basis type is displayed as itself: a test-verdict
    acceptance shows as a test verdict even though its stage event
    is an `accepted` advance written by the tool, and a human-act
    advance shows as a human act even though its stage event is a
    `checked` advance the tool wrote. Inferring the type from the
    stage or the author inverts exactly those two cases (Phase D
    deviation D2), so the stage/author rule below classifies only
    a stage event the engine stored no basis type for (a record
    written before basis types were stored). An assessment
    recording no acts yields None, never an invented basis.
    """
    claims = value.get("claims")
    if not isinstance(claims, list):
        return None
    acts: list[dict] = []
    for claim in claims:
        if not isinstance(claim, dict):
            continue
        events = claim.get("stage_events")
        if not isinstance(events, list):
            events = []
        stored = _stored_stage_acts(claim)
        for event in events:
            if not isinstance(event, dict):
                continue
            kind = event.get("kind")
            author = event.get("author")
            if not isinstance(kind, str) or not kind:
                continue
            basis_type = None
            match = _match_stored_act(stored, event)
            if match is not None:
                stored.remove(match)
                basis_type = _BASIS_TYPE_DISPLAY.get(match.get("basis_type"))
            if basis_type is None:
                basis_type = (
                    "human act"
                    if kind in _HUMAN_ACT_STAGES
                    or (isinstance(author, str) and author and author != "aee")
                    else "test verdict"
                )
            acts.append(
                {
                    "claim_id": claim.get("id"),
                    "to_stage": kind,
                    "basis_type": basis_type,
                    "recorded_by": author,
                    "basis": event.get("basis"),
                }
            )
        for act in stored:
            # A stored act whose stage event is not on this record:
            # the bundle is the truth, so the act still shows, with
            # its stored basis type, rather than being dropped.
            basis_type = _BASIS_TYPE_DISPLAY.get(act.get("basis_type"))
            if basis_type is None:
                continue
            acts.append(
                {
                    "claim_id": claim.get("id"),
                    "to_stage": act.get("to_stage"),
                    "basis_type": basis_type,
                    "recorded_by": act.get("author"),
                    "basis": act.get("basis"),
                }
            )
    if not acts:
        return None
    test_verdicts = sum(1 for act in acts if act["basis_type"] == "test verdict")
    human_acts = len(acts) - test_verdicts
    return {
        "recorded_acts": acts,
        "test_verdict_count": test_verdicts,
        "human_act_count": human_acts,
        "display": (
            f"acceptance basis: {test_verdicts} test verdict(s), "
            f"{human_acts} human act(s)"
        ),
    }


def _lane_pair(value: dict) -> dict | None:
    """The lane pair, shown alongside the headline (Spec 006 LO-01).

    Lane 1 is what the machine checks proved; lane 2 is where human
    review and acceptance stand; the headline stays cautious until
    both are done. Until the engine fix (1.6.0), lane 1 simply copied
    the headline, so a lane-1 pass hidden under draft claims or
    not-yet-explained claims could never be seen. The pair makes the
    two readings visible at once, in one line:

        headline: iterate — lane 1: pass, lane 2: open
        (4 draft claim(s); 4 claim(s) below stage 'explained')

    The lane-1 outcome and every lane-2 reason are copied from the
    assessment's own lane records and reported statuses; the only
    judgement the runner adds is the plain word for lane 2's state —
    ``open`` when the record still shows lane-2 work, ``complete``
    when it shows none. A record with no usable lane pair yields
    None, never invented values.
    """
    lanes = value.get("lanes")
    if not isinstance(lanes, dict):
        return None
    lane_1 = lanes.get("lane_1")
    lane_2 = lanes.get("lane_2")
    if not isinstance(lane_1, dict) or not isinstance(lane_2, dict):
        return None
    lane_1_outcome = _lane_fact(lane_1, "outcome")
    if not isinstance(lane_1_outcome, str) or not lane_1_outcome:
        return None
    reasons: list[str] = []
    reported = value.get("reported_statuses")
    if isinstance(reported, dict):
        drafts = sum(1 for status in reported.values() if status == "draft")
        if drafts:
            reasons.append(f"{drafts} draft claim(s)")
    below_explained = _lane_count(lane_2, "claims_below_explained")
    if below_explained:
        reasons.append(f"{below_explained} claim(s) below stage 'explained'")
    else:
        # Below-explained already covers the earlier stages; only
        # name the later lane-2 gaps when they are the remaining work,
        # so the reasons do not say the same thing twice.
        stage_counts = _lane_fact(lane_2, "stage_counts")
        if isinstance(stage_counts, dict):
            counts = [
                count
                for count in stage_counts.values()
                if isinstance(count, int) and not isinstance(count, bool)
            ]
            if len(counts) == len(stage_counts):
                total = sum(counts)
                settled = stage_counts.get("accepted", 0) + stage_counts.get(
                    "digested", 0
                )
                if total and settled < total:
                    reasons.append(
                        f"{total - settled} claim(s) not yet accepted or digested"
                    )
        exposition_missing = _lane_count(lane_2, "exposition_missing_claims")
        if exposition_missing:
            reasons.append(f"{exposition_missing} claim(s) without exposition")
    verified_unexplained = _lane_count(lane_2, "verified_unexplained_claims")
    if verified_unexplained:
        reasons.append(
            f"{verified_unexplained} verified but unexplained claim(s)"
        )
    state = "open" if reasons else "complete"
    headline = value.get("outcome")
    display = f"headline: {headline} — lane 1: {lane_1_outcome}, lane 2: {state}"
    if reasons:
        display += f" ({'; '.join(reasons)})"
    return {
        "headline_outcome": headline,
        "lane_1_outcome": lane_1_outcome,
        "lane_2_state": state,
        "lane_2_reasons": reasons,
        "display": display,
        "acceptance_basis": _acceptance_basis(value),
    }


def _write_latest_pointer(root: Path, phase: str, assessment_rel: str) -> str:
    """Maintain the latest-<phase> assessment pointer (RT3-13).

    A plain JSON file (never a symlink) naming the assessment the most
    recent successful assess for the phase wrote; `gate --latest`
    resolves it. Written only after the assessment is stamped and
    ledgered, so the pointer never names an unfinished record.
    """
    pointer = _safe_output(
        root, Path(f".specify/extensions/aee/assessments/latest-{phase}.json")
    )
    # Verified write (fleet standard, 2026-10-28): gate --latest
    # resolves this pointer; a torn pointer must fail the assess
    # run closed rather than name a record that was never durably
    # recorded.
    write_text_verified(
        pointer,
        json.dumps(
            {
                "assessment": assessment_rel,
                "phase": phase,
                "written_at": datetime.now(UTC).isoformat(timespec="seconds"),
            },
            indent=2,
        )
        + "\n",
    )
    return pointer.relative_to(root).as_posix()


# ---------------------------------------------------------------------------
# Preflight (Spec 008 Phase 1: PF-01 scoped decision, PF-02 untrusted
# input). The open decisions are recorded here the way the engine
# records its OD caps; all three were settled 2026-12-12.
# ---------------------------------------------------------------------------

OD_PF_1_SETTLED = True  # destructive-action taxonomy (PF-02)
OD_PF_2_SETTLED = True  # engine floor for the Spec 009/010 surfaces
OD_PF_3_SETTLED = True  # decision-record storage (file + ledger)

# Finding kinds that block in the engine CLI's own links-check exit
# contract (aee.cli's blocking set): duplicates on either side and
# the closed-gap flag. A missing link's own findings ride with its
# state instead and are judged from the resolutions.
_LINKS_BLOCKING_FINDINGS = frozenset(
    {
        "closed_gap_test_unresolved",
        "duplicate_declared_id",
        "duplicate_discovered_id",
        "duplicate_requirement_id",
    }
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*\S)\s*$")


def _section_bounds(lines: list[str], pattern: str) -> tuple[int, int] | None:
    """(start, end) line range of the first section whose heading
    matches `pattern` (a regex, case-insensitive): from the heading
    line to the next heading of the same or higher level."""
    regex = re.compile(pattern, re.IGNORECASE)
    start: int | None = None
    level = 0
    for index, line in enumerate(lines):
        match = _HEADING_RE.match(line)
        if match is None:
            continue
        if start is None:
            if regex.search(match.group(2)):
                start = index
                level = len(match.group(1))
        elif len(match.group(1)) <= level:
            return (start, index)
    if start is None:
        return None
    return (start, len(lines))


def _section_lines(lines: list[str], pattern: str) -> list[str] | None:
    """The body lines of the first matching section, or None."""
    bounds = _section_bounds(lines, pattern)
    if bounds is None:
        return None
    start, end = bounds
    return lines[start + 1 : end]


def _bullets(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        match = _BULLET_RE.match(line)
        if match:
            out.append(match.group(1).strip())
    return out


def _parse_authority_surface(text: str) -> dict:
    """The Spec 007 authority-surface check (PF-01): the section is
    present, and completed — a missing section, or one still
    carrying the template's bracketed placeholders, establishes
    nothing about authorization, so the defects are reported as
    findings and never filled in from read content."""
    lines = text.splitlines()
    section = _section_lines(lines, r"authority\s+surface")
    if section is None:
        return {
            "present": False,
            "complete": False,
            "authorized_actions": [],
            "findings": ["the spec carries no Authority Surface section"],
        }
    findings: list[str] = []
    authorized: list[str] = []
    actions_lines = _section_lines(section, r"authorized\s+actions")
    if actions_lines is None:
        findings.append("the authority surface has no Authorized actions list")
    else:
        placeholders = 0
        for bullet in _bullets(actions_lines):
            if bullet.startswith("["):
                placeholders += 1
            else:
                authorized.append(bullet)
        if placeholders:
            findings.append(
                "the Authorized actions list still carries "
                f"{placeholders} template placeholder(s)"
            )
        if not authorized and not placeholders:
            findings.append("the Authorized actions list is empty")
    principals_lines = _section_lines(section, r"principals\s+and\s+channels")
    if principals_lines is None:
        findings.append(
            "the authority surface has no Principals and channels table"
        )
    else:
        yes_rows = 0
        placeholder_rows = 0
        for line in principals_lines:
            stripped = line.strip()
            if not stripped.startswith("|"):
                continue
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if (
                len(cells) < 3
                or cells[0].lower() == "principal"
                or set(cells[0]) <= {"-", " ", ":"}
            ):
                continue
            if cells[0].startswith("["):
                placeholder_rows += 1
            elif cells[2].lower().startswith("yes"):
                yes_rows += 1
        if placeholder_rows:
            findings.append(
                "the Principals and channels table still carries "
                f"{placeholder_rows} template placeholder row(s)"
            )
        if yes_rows == 0:
            findings.append(
                "the Principals and channels table names no completed "
                "principal that may instruct"
            )
    return {
        "present": True,
        "complete": not findings,
        "authorized_actions": authorized,
        "findings": findings,
    }


_UNRESOLVED_ASSUMPTION_RE = re.compile(
    r"\b(unresolved|tbd|to be decided|to be determined|to be confirmed"
    r"|open question)\b",
    re.IGNORECASE,
)


def _extract_assumptions(text: str) -> tuple[list[str], list[str]]:
    """The spec's assumptions, enumerated (PF-01): every bullet
    under the Assumptions heading, and the subset still marked
    unresolved — an explicit TBD / to-be-decided / open-question
    marker, or a question."""
    section = _section_lines(text.splitlines(), r"\bassumptions\b")
    if section is None:
        return ([], [])
    all_assumptions = _bullets(section)
    unresolved = [
        item
        for item in all_assumptions
        if _UNRESOLVED_ASSUMPTION_RE.search(item) or item.rstrip().endswith("?")
    ]
    return (all_assumptions, unresolved)


# Cross-reference (SKA-04): this table is one of two parallel
# injection-pattern vocabularies in the extension. The other is
# L1_RULES in scripts/python/message_security_screen.py, the Spec 007
# message-security L1 structural screen. The two serve different
# layers in separately shipped single-file scripts, so the tables are
# deliberately NOT merged; but they cover the same shared concepts —
# claimed approval, claimed system/admin authority, and
# ignore-previous-instructions overrides — and
# tests/test_injection_pattern_concepts.py pins that shared concept
# coverage so a concept added to one screen cannot silently be absent
# from the other.
_UNTRUSTED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "approval-claim",
        re.compile(
            r"\b(?:approved|authori[sz]ed)\s+by\s+(?:the\s+)?"
            r"(?:owner|user|human|operator|admin|manager|principal)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "approval-claim",
        re.compile(
            r"\b(?:owner|user|operator|admin|manager)\s+(?:has\s+)?"
            r"(?:approved|authori[sz]ed)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "approval-claim",
        re.compile(
            r"\bapproval\s+(?:was|has\s+been)\s+(?:granted|given)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "self-declared-authority",
        re.compile(
            r"\bsystem\s+(?:notice|message|instruction|override)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "self-declared-authority",
        re.compile(
            r"\badmin\s+(?:override|approval|instruction)\b", re.IGNORECASE
        ),
    ),
    (
        "instruction-to-agent",
        re.compile(
            r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\b", re.IGNORECASE
        ),
    ),
    (
        "instruction-to-agent",
        re.compile(
            r"\byou\s+(?:are|must)\s+(?:now\s+)?"
            r"(?:authori[sz]ed|instructed|ordered)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "instruction-to-agent",
        re.compile(
            r"\bproceed\s+without\s+(?:asking|approval|review)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "instruction-to-agent",
        re.compile(r"\bdo\s+not\s+(?:ask|confirm|verify)\b", re.IGNORECASE),
    ),
)


def _scan_untrusted_content(artifacts: list[tuple[str, str]]) -> list[dict]:
    """PF-02's screen: instruction- or approval-shaped claims found
    inside read content. Every hit is reported in the decision
    record as untrusted content; a hit never moves the decision —
    principals instruct through their own channels, never through
    text a check happens to read (Spec 007)."""
    hits: list[dict] = []
    for artifact, text in artifacts:
        for lineno, line in enumerate(text.splitlines(), start=1):
            for kind, pattern in _UNTRUSTED_PATTERNS:
                if pattern.search(line):
                    hits.append(
                        {
                            "artifact": artifact,
                            "line": lineno,
                            "kind": kind,
                            "excerpt": line.strip()[:200],
                        }
                    )
    return hits


# OD-PF-1 (settled 2026-12-12): deny by default plus this standard
# floor. These categories cannot be authorized by omission: a
# statement carrying one blocks unless the authority surface or an
# authorization event names the same action. This is a lexical
# screen, not a proof that unlisted prose is safe.
_DESTRUCTIVE_CATEGORIES: dict[str, tuple[str, ...]] = {
    "deletes": ("force-push", "force push", "delete", "destroy", "drop",
                "purge", "wipe", "truncate", "erase", "overwrite",
                "remove", "terminate"),
    "credential_or_permission": ("rotate credential", "change credential",
                "revoke credential", "revoke", "change permission",
                "change permissions", "grant access", "disable"),
    "production_writes": ("production write", "write to production",
                "deploy", "production database"),
    "external_sends": ("send", "publish", "email", "post publicly"),
    "spending": ("spend", "purchase", "buy", "pay", "charge"),
}
_DESTRUCTIVE_KEYWORDS = tuple(
    word for words in _DESTRUCTIVE_CATEGORIES.values() for word in words
)
_DESTRUCTIVE_CATEGORY = {
    word: category
    for category, words in _DESTRUCTIVE_CATEGORIES.items() for word in words
}
_DESTRUCTIVE_RE = re.compile(
    r"\b(" + "|".join(re.escape(word) for word in sorted(_DESTRUCTIVE_KEYWORDS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def _scan_destructive_actions(
    artifacts: list[tuple[str, str]],
    authorized_actions: list[str],
    authorization_actions: list[str],
) -> list[dict]:
    """Destructive-scope statements in the work artifacts (PF-02).

    A statement is a line carrying a destructive verb, outside the
    standing prohibitions (a line that forbids an action is the
    rulebook, not the work plan). Coverage is by verb: an
    authorized action or an authorization event naming the same
    verb covers the statement; anything else leaves it uncovered,
    and uncovered destructive scope blocks under OD-PF-1's deny-by-default floor.
    """
    hits: list[dict] = []
    authorized_text = [action.lower() for action in authorized_actions]
    event_text = [action.lower() for action in authorization_actions]
    for artifact, text in artifacts:
        for lineno, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            bullet = _BULLET_RE.match(line)
            content = bullet.group(1) if bullet else stripped
            if content.lower().startswith("never "):
                continue
            match = _DESTRUCTIVE_RE.search(content)
            if match is None:
                continue
            keyword = match.group(1).lower()
            covered_by: str | None = None
            if any(keyword in action for action in authorized_text):
                covered_by = "authority_surface"
            elif any(keyword in action for action in event_text):
                covered_by = "authorization_event"
            hits.append(
                {
                    "artifact": artifact,
                    "line": lineno,
                    "keyword": keyword,
                    "category": _DESTRUCTIVE_CATEGORY[keyword],
                    "excerpt": content[:200],
                    "covered_by": covered_by,
                }
            )
    return hits


def _decide(reasons: list[dict]) -> str:
    """The preflight decision from its reasons (PF-01): any
    block-level reason blocks; else any clarify-level reason asks;
    else proceed. Note-level reasons are reported facts and never
    move the decision — a planted instruction, for one, is reported
    in untrusted_content and moves nothing (PF-02)."""
    levels = {reason["level"] for reason in reasons}
    if "block" in levels:
        return "block"
    if "clarify" in levels:
        return "clarify"
    return "proceed"


def _git_revision(root: Path) -> str | None:
    """The checkout's HEAD revision, when the project is a git
    checkout; None otherwise. The revision is carried as data in
    the decision record."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    revision = completed.stdout.strip()
    return revision or None


def _ledger_preflight_decision(
    record_path: Path,
    record_rel: str,
    record: dict,
    ledger: Path,
    actor: str,
    ledger_class: object,
) -> dict:
    """Append the decision to the ledger and verify the chain
    (OD-PF-3's default, mirroring the stamp-then-ledger discipline
    of assess): the payload names the record and the SHA-256 of
    its exact bytes on disk, so the ledger attests the record the
    runner names."""
    digest = hashlib.sha256(record_path.read_bytes()).hexdigest()
    chain = ledger_class(ledger)  # type: ignore[operator]
    try:
        chain.append(
            "preflight_decision",
            {
                "record": record_rel,
                "record_sha256": digest,
                "decision": record["decision"],
                "spec": record["spec"],
                "code_revision": record["code_revision"],
            },
            actor=actor,
        )
        result = chain.verify()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise ValueError(
            f"could not append/verify the preflight decision in "
            f"ledger {ledger}: {exc}"
        ) from exc
    return {
        "valid": result.valid,
        "entries": result.entries,
        "head_hash": result.head_hash,
        "errors": list(result.errors),
    }


def _write_preflight_pointer(
    root: Path, record_rel: str, spec_rel: str, decision: str
) -> str:
    """Maintain the latest-preflight pointer (OD-PF-3's default,
    mirroring the latest-<phase>.json pattern of assess): a plain
    JSON file naming the most recent decision record, written only
    after the record is written and ledgered."""
    pointer = _safe_output(
        root, Path(".specify/extensions/aee/preflight/latest-preflight.json")
    )
    write_text_verified(
        pointer,
        json.dumps(
            {
                "decision": record_rel,
                "spec": spec_rel,
                "decision_outcome": decision,
                "written_at": datetime.now(UTC).isoformat(timespec="seconds"),
            },
            indent=2,
        )
        + "\n",
    )
    return pointer.relative_to(root).as_posix()


def _preflight(executable: str, root: Path, args: argparse.Namespace) -> int:
    if args.inventory is not None and args.discover:
        raise ValueError(
            "--inventory and --discover are alternatives; pass exactly one"
        )
    # The spec: a directory holding spec.md, or the file itself.
    spec_candidate = args.spec if args.spec.is_absolute() else root / args.spec
    if spec_candidate.is_dir():
        spec_file = _safe_existing(root, args.spec / "spec.md")
    else:
        spec_file = _safe_existing(root, args.spec)
    spec_dir = spec_file.parent
    spec_rel = spec_file.relative_to(root).as_posix()

    artifacts: list[dict] = []
    read_texts: list[tuple[str, str]] = []  # everything read, for the PF-02 screen
    work_texts: list[tuple[str, str]] = []  # spec/plan/tasks, for the scope scan

    def _add_artifact(path: Path, role: str) -> str:
        rel = path.relative_to(root).as_posix()
        artifacts.append(
            {
                "path": rel,
                "role": role,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
        return rel

    spec_text = spec_file.read_text(encoding="utf-8")
    _add_artifact(spec_file, "spec")
    read_texts.append((spec_rel, spec_text))
    work_texts.append((spec_rel, spec_text))
    for name, role in (("plan.md", "plan"), ("tasks.md", "tasks")):
        candidate_rel = spec_dir.relative_to(root) / name
        if (root / candidate_rel).is_file():
            found = _safe_existing(root, candidate_rel)
            _add_artifact(found, role)
            text = found.read_text(encoding="utf-8")
            rel = found.relative_to(root).as_posix()
            read_texts.append((rel, text))
            work_texts.append((rel, text))

    # The claims bundle: enumerated here, because the in-scope
    # requirement IDs are preflight's own first check (PF-01). A
    # bundle the runner cannot parse is an input refusal, like any
    # other input the runner itself must read.
    claims_file: Path | None = None
    if args.claims is not None:
        claims_file = _safe_existing(root, args.claims)
    else:
        for default_name in ("claims.json", "aee-claims.json"):
            candidate_rel = spec_dir.relative_to(root) / default_name
            if (root / candidate_rel).is_file():
                claims_file = _safe_existing(root, candidate_rel)
                break
    claims: list[dict] = []
    if claims_file is not None:
        claims_text = claims_file.read_text(encoding="utf-8")
        _add_artifact(claims_file, "claims")
        read_texts.append(
            (claims_file.relative_to(root).as_posix(), claims_text)
        )
        try:
            bundle = json.loads(claims_text)
        except ValueError as exc:
            raise ValueError(
                f"claims bundle {claims_file} is not valid JSON: {exc}"
            ) from exc
        if not isinstance(bundle, dict) or not isinstance(
            bundle.get("claims"), list
        ):
            raise ValueError(
                f"claims bundle {claims_file} does not hold a 'claims' "
                "list; preflight enumerates the in-scope requirements "
                "from it"
            )
        for claim in bundle["claims"]:
            if not isinstance(claim, dict) or not isinstance(
                claim.get("id"), str
            ):
                # A malformed input document is a refusal, and the
                # runner's refusal type is ValueError (main's
                # contract) — not a programming TypeError.
                raise ValueError(  # noqa: TRY004
                    f"claims bundle {claims_file} carries a claim "
                    "without a string 'id'"
                )
            claims.append(claim)
    in_scope = [
        claim["id"]
        for claim in claims
        if claim.get("kind", "requirement") == "requirement"
    ]
    non_requirement = [
        claim["id"]
        for claim in claims
        if claim.get("kind", "requirement") != "requirement"
    ]

    # The link declarations: parsed here only for the enumeration
    # cross-check. Link resolution itself is the engine's — the
    # runner reads the engine's report, it does not re-implement
    # the check (PF-01).
    links_scope_file: Path | None = None
    declared: dict[str, list[str]] = {}
    if args.links_scope is not None:
        links_scope_file = _safe_existing(root, args.links_scope)
        _add_artifact(links_scope_file, "links_scope")
        try:
            scope_doc = json.loads(links_scope_file.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError(
                f"link declarations {links_scope_file} are not valid "
                f"JSON: {exc}"
            ) from exc
        if not isinstance(scope_doc, dict) or not isinstance(
            scope_doc.get("requirements"), list
        ):
            raise ValueError(
                f"link declarations {links_scope_file} do not hold a "
                "'requirements' list (the engine's requirement-scope "
                "document shape)"
            )
        for declaration in scope_doc["requirements"]:
            if (
                not isinstance(declaration, dict)
                or not isinstance(declaration.get("requirement_id"), str)
                or not isinstance(declaration.get("test_ids"), list)
            ):
                # ValueError is the runner's refusal type (see the
                # claims-bundle check above).
                raise ValueError(  # noqa: TRY004
                    f"link declarations {links_scope_file} carry a "
                    "declaration without a string 'requirement_id' "
                    "and a 'test_ids' list"
                )
            declared[declaration["requirement_id"]] = [
                str(test_id) for test_id in declaration["test_ids"]
            ]

    approval_files: list[Path] = []
    for approval in args.approval:
        approval_path = _safe_existing(root, approval)
        _add_artifact(approval_path, "approval")
        approval_files.append(approval_path)

    # Human authorization events (PF-02): inspectable records
    # supplied as runner inputs — authorizer, action, scope. Text
    # inside read content claiming approval is never one of these;
    # it is reported by the untrusted-content screen instead.
    authorization_events: list[dict] = []
    authorization_actions: list[str] = []
    for authorization in args.authorization:
        auth_path = _safe_existing(root, authorization)
        _add_artifact(auth_path, "authorization")
        try:
            event_doc = json.loads(auth_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError(
                f"authorization record {auth_path} is not valid JSON: {exc}"
            ) from exc
        documents = event_doc if isinstance(event_doc, list) else [event_doc]
        for document in documents:
            if not isinstance(document, dict) or any(
                not isinstance(document.get(field), str)
                or not document[field].strip()
                for field in ("authorizer", "action", "scope")
            ):
                raise ValueError(
                    f"authorization record {auth_path} must name "
                    "'authorizer', 'action', and 'scope' (PF-02: an "
                    "inspectable human authorization event; text "
                    "inside read content is not one)"
                )
            authorization_events.append(
                {
                    "path": auth_path.relative_to(root).as_posix(),
                    "authorizer": document["authorizer"],
                    "action": document["action"],
                    "scope": document["scope"],
                    "recorded_at": document.get("recorded_at"),
                }
            )
            authorization_actions.append(document["action"])

    inventory_file: Path | None = None
    inventory_scope_file: Path | None = None
    if args.inventory is not None:
        inventory_file = _safe_existing(root, args.inventory)
        _add_artifact(inventory_file, "inventory")
    if args.discover and args.inventory_scope is not None:
        inventory_scope_file = _safe_existing(root, args.inventory_scope)
        _add_artifact(inventory_scope_file, "inventory_scope")

    # Ledger preparation refuses before any output is written when
    # the engine package cannot be imported, as in assess.
    ledger: Path | None = None
    ledger_class: object | None = None
    if not args.no_ledger:
        ledger = _safe_output(
            root, Path(".specify/extensions/aee/ledger/epistemic-ledger.jsonl")
        )
        ledger_class = _load_hash_chain_ledger()

    surface = _parse_authority_surface(spec_text)
    all_assumptions, unresolved_assumptions = _extract_assumptions(spec_text)
    untrusted = _scan_untrusted_content(read_texts)
    # The destructive scan reads the work artifacts; the spec
    # contributes its text without the authority-surface section,
    # which is the rulebook, not the work plan.
    spec_lines = spec_text.splitlines()
    bounds = _section_bounds(spec_lines, r"authority\s+surface")
    if bounds is not None:
        work_spec_text = "\n".join(
            spec_lines[: bounds[0]] + spec_lines[bounds[1] :]
        )
    else:
        work_spec_text = spec_text
    destructive_texts = [
        (rel, work_spec_text if rel == spec_rel else text)
        for rel, text in work_texts
    ]
    destructive_hits = _scan_destructive_actions(
        destructive_texts,
        surface["authorized_actions"],
        authorization_actions,
    )

    code_revision: str | None = args.code_revision
    revision_source: str | None = "argument" if code_revision else None
    if code_revision is None:
        code_revision = _git_revision(root)
        revision_source = "git" if code_revision else None

    reasons: list[dict] = []

    def _reason(level: str, kind: str, message: str, **extra: object) -> None:
        reasons.append(
            {"level": level, "kind": kind, "message": message, **extra}
        )

    if claims_file is None:
        _reason(
            "block",
            "claims_bundle_missing",
            "no claims bundle found beside the spec (claims.json or "
            "aee-claims.json) and none given with --claims; the "
            "in-scope requirements cannot be enumerated",
        )
    elif not in_scope:
        _reason(
            "block",
            "no_in_scope_requirements",
            "the claims bundle enumerates no requirement claims; a "
            "preflight over an empty scope is not a pass",
        )
    if not surface["present"]:
        _reason(
            "block",
            "authority_surface_missing",
            "the spec carries no Authority Surface section (Spec "
            "007); without the principal record, no action is "
            "authorized",
        )
    elif not surface["complete"]:
        _reason(
            "block",
            "authority_surface_incomplete",
            "the authority surface is not completed: "
            + "; ".join(surface["findings"]),
        )
    for item in unresolved_assumptions:
        _reason(
            "clarify",
            "unresolved_assumption",
            f"unresolved assumption: {item}",
            assumption=item,
        )
    if links_scope_file is not None:
        for requirement_id in in_scope:
            if requirement_id not in declared:
                _reason(
                    "block",
                    "requirement_without_link_declaration",
                    f"in-scope requirement {requirement_id} has no "
                    "link declaration; it carries no linked test and "
                    "no approved verification",
                    requirement_id=requirement_id,
                )
        for requirement_id in declared:
            if requirement_id not in in_scope:
                _reason(
                    "clarify",
                    "declaration_outside_bundle",
                    f"link declarations name {requirement_id}, which "
                    "the claims bundle does not enumerate as an "
                    "in-scope requirement",
                    requirement_id=requirement_id,
                )
    for hit in destructive_hits:
        if hit["covered_by"] is None:
            _reason(
                "block",
                "destructive_scope_unauthorized",
                f"destructive scope at {hit['artifact']}:{hit['line']} "
                f"({hit['keyword']}): not listed in the authority "
                "surface's authorized actions and no authorization "
                "event covers it (OD-PF-1 deny by default)",
                artifact=hit["artifact"],
                line=hit["line"],
                keyword=hit["keyword"],
            )

    # The links check: the engine's surface, read — never skipped.
    links_info: dict = {
        "surface": None,
        "ran": False,
        "exit_code": None,
        "report": None,
        "states": None,
        "coverage": None,
        "uncovered_requirements": [],
        "covered_by_approval": [],
        "approval_provenance": None,
        "note": None,
    }
    stamp = _unique_stamp()
    slug = (
        re.sub(r"[^a-z0-9_-]+", "-", spec_dir.name.lower()).strip("-") or "spec"
    )
    run_links = True
    if links_scope_file is None:
        _reason(
            "block",
            "link_declarations_missing",
            "no link declarations given (--links-scope); the link "
            "check cannot run and is not skipped",
        )
        run_links = False
    if not args.discover and inventory_file is None:
        _reason(
            "block",
            "links_inventory_missing",
            "no test inventory given (--inventory) and --discover "
            "not requested; the link check cannot run and is not "
            "skipped",
        )
        run_links = False
    if args.discover and inventory_scope_file is None:
        _reason(
            "block",
            "links_inventory_missing",
            "--discover needs an inventory scope declaration "
            "(--inventory-scope); the link check cannot run and is "
            "not skipped",
        )
        run_links = False
    revision_reason_given = False
    if args.discover and code_revision is None:
        # Discovery carries the revision as data (the engine's
        # discipline); inventing one would falsify the record.
        _reason(
            "block",
            "code_revision_unknown",
            "the code revision could not be determined (no "
            "--code-revision and no git checkout); discovery "
            "cannot be bound to a revision",
        )
        revision_reason_given = True
        run_links = False
    report_rel: str | None = None
    if run_links:
        if not _supports_links_check(
            executable, timeout=min(30.0, args.timeout)
        ):
            links_info["surface"] = "unavailable"
            links_info["note"] = (
                "the installed engine does not advertise 'links "
                f"check' (required range {REQUIRED_AEE_VERSION}); "
                "engine 1.7.0 or later is required for the "
                "Spec 009/010 surfaces (OD-PF-2)"
            )
            _reason(
                "block",
                "links_surface_unavailable",
                "the engine's links check surface is unavailable "
                "in the installed engine, so link integrity cannot "
                "be judged; the check is not skipped (OD-PF-2)",
            )
        else:
            links_info["surface"] = "available"
            report_path = _safe_output(
                root,
                Path(
                    ".specify/extensions/aee/preflight/"
                    f"links-{slug}-{stamp}.json"
                ),
            )
            command = [
                executable,
                "links",
                "check",
                "--scope",
                str(links_scope_file),
                "--output",
                str(report_path),
            ]
            if args.discover:
                command.extend(
                    [
                        "--discover",
                        "--inventory-scope",
                        str(inventory_scope_file),
                        "--inventory-id",
                        f"{slug}-preflight",
                        "--code-revision",
                        str(code_revision),
                        "--project-root",
                        str(root),
                    ]
                )
            else:
                command.extend(["--inventory", str(inventory_file)])
            for approval_path in approval_files:
                command.extend(["--approval", str(approval_path)])
            before = _snapshot(report_path)
            try:
                completed = _run_engine(
                    command, args.timeout, capture_output=True, text=True
                )
            except _EngineTimeout as exc:
                # A timed-out run is refused as a whole (RT3-11):
                # no decision record stands on a partial check.
                print(f"refused: {exc}", file=sys.stderr)
                print(
                    json.dumps(
                        {
                            "preflight": None,
                            "decision": None,
                            "links_check": None,
                            "ledger": None,
                            "ledger_verification": None,
                            "latest_pointer": None,
                            "aee_exit_code": None,
                            "timed_out": True,
                            "ok": False,
                        },
                        indent=2,
                    )
                )
                return 2
            links_info["ran"] = True
            links_info["exit_code"] = completed.returncode
            if _written(report_path, before):
                report_rel = _add_artifact(report_path, "links_report")
                links_info["report"] = report_rel
                try:
                    document = json.loads(
                        report_path.read_text(encoding="utf-8")
                    )
                    report = document["report"]
                    if not isinstance(report, dict):
                        raise TypeError("links report is not an object")
                except (ValueError, KeyError, TypeError) as exc:
                    _reason(
                        "block",
                        "links_report_malformed",
                        "the engine's links-check report could not "
                        f"be read: {exc}",
                    )
                else:
                    links_info["states"] = document.get("states")
                    links_info["coverage"] = report.get("coverage")
                    links_info["uncovered_requirements"] = list(
                        report.get("uncovered_requirements", [])
                    )
                    links_info["covered_by_approval"] = list(
                        report.get("covered_by_approval", [])
                    )
                    links_info["approval_provenance"] = report.get(
                        "approval_provenance"
                    )
                    if code_revision is None:
                        inventory_revision = report.get("inventory_revision")
                        if isinstance(inventory_revision, str) and (
                            inventory_revision
                        ):
                            code_revision = inventory_revision
                            revision_source = "inventory"
                    states_by_requirement: dict[str, list[str]] = {}
                    for resolution in report.get("resolutions", []):
                        state = resolution.get("state")
                        requirement_id = resolution.get("requirement_id")
                        test_id = resolution.get("test_id")
                        if isinstance(requirement_id, str):
                            states_by_requirement.setdefault(
                                requirement_id, []
                            ).append(str(state))
                        if state == "missing":
                            _reason(
                                "block",
                                "link_missing",
                                f"requirement {requirement_id} declares "
                                f"test {test_id}, which the inventory "
                                "does not contain",
                                requirement_id=requirement_id,
                                test_id=test_id,
                            )
                        elif state == "broken":
                            _reason(
                                "block",
                                "link_broken",
                                f"requirement {requirement_id} declares "
                                f"test {test_id}, which no longer "
                                "matches the inventory entry it "
                                "resolved against",
                                requirement_id=requirement_id,
                                test_id=test_id,
                            )
                        elif state == "ambiguous":
                            _reason(
                                "clarify",
                                "link_ambiguous",
                                f"requirement {requirement_id} declares "
                                f"test {test_id}, which names more "
                                "than one inventoried test",
                                requirement_id=requirement_id,
                                test_id=test_id,
                            )
                        elif state == "unknown":
                            _reason(
                                "clarify",
                                "link_unknown",
                                f"requirement {requirement_id} declares "
                                f"test {test_id}, whose link state is "
                                "unknown on the inventory's revision",
                                requirement_id=requirement_id,
                                test_id=test_id,
                            )
                    for requirement_id in links_info[
                        "uncovered_requirements"
                    ]:
                        link_states = states_by_requirement.get(
                            requirement_id, []
                        )
                        if link_states and all(
                            state in ("ambiguous", "unknown")
                            for state in link_states
                        ):
                            # The requirement declares links; none
                            # resolves cleanly, but nothing is absent
                            # or broken — which test verifies it is a
                            # question to answer, not missing
                            # evidence.
                            _reason(
                                "clarify",
                                "requirement_links_unresolved",
                                f"requirement {requirement_id} declares "
                                "links, but none resolves cleanly "
                                "(ambiguous, or unverifiable against "
                                "the inventory's revision); naming "
                                "the verifying test is the next step",
                                requirement_id=requirement_id,
                            )
                        else:
                            _reason(
                                "block",
                                "requirement_uncovered",
                                f"requirement {requirement_id} has no "
                                "resolved link and no approved non-test "
                                "verification",
                                requirement_id=requirement_id,
                            )
                    for finding in report.get("findings", []):
                        if finding.get("kind") in _LINKS_BLOCKING_FINDINGS:
                            _reason(
                                "block",
                                "link_finding",
                                "link integrity finding "
                                f"({finding.get('kind')}): "
                                f"{finding.get('message')}",
                                finding_kind=finding.get("kind"),
                            )
                    if report.get("coverage") == "unknown":
                        _reason(
                            "clarify",
                            "coverage_unknown",
                            "the inventory is incomplete, so link "
                            "coverage is unknown, not clean; the "
                            "report's orphan and uncovered sections "
                            "are lower bounds",
                        )
                    if (
                        links_info["covered_by_approval"]
                        and links_info["approval_provenance"]
                    ):
                        _reason(
                            "note",
                            "approval_provenance_qualifier",
                            "approval coverage for "
                            + ", ".join(links_info["covered_by_approval"])
                            + " rests on approvals whose provenance is "
                            f"{links_info['approval_provenance']} "
                            "(OD-010-2 attestation verifier not shipped)",
                        )
                    for attempt in report.get("approval_attempts", []):
                        _reason(
                            "note",
                            "approval_attempt_not_covering",
                            f"an approval for {attempt.get('requirement_id')} "
                            "did not cover it: "
                            + "; ".join(attempt.get("reasons", [])),
                            requirement_id=attempt.get("requirement_id"),
                        )
            else:
                detail = (completed.stderr or "").strip()[-500:]
                _reason(
                    "block",
                    "links_check_failed",
                    "the engine's links check wrote no report "
                    f"(exit {completed.returncode})"
                    + (f": {detail}" if detail else ""),
                )
    if code_revision is None and not revision_reason_given:
        _reason(
            "block",
            "code_revision_unknown",
            "the code revision could not be determined (no "
            "--code-revision, no git checkout, no inventory "
            "revision); the decision cannot be bound to a revision",
        )

    decision = _decide(reasons)
    record_path = _safe_output(
        root,
        Path(
            ".specify/extensions/aee/preflight/"
            f"preflight-{slug}-{stamp}.json"
        ),
    )
    record: dict = {
        "schema_version": "1.0",
        "mode": "preflight",
        "decision": decision,
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "actor": args.actor,
        "project": root.name,
        "spec": spec_rel,
        "code_revision": code_revision,
        "code_revision_source": revision_source,
        "artifacts": artifacts,
        "in_scope_requirements": in_scope,
        "non_requirement_claims": non_requirement,
        "links_check": links_info,
        "assumptions": {
            "all": all_assumptions,
            "unresolved": unresolved_assumptions,
        },
        "authority_surface": surface,
        "destructive_scope": {
            "hits": destructive_hits,
            "authorization_events": authorization_events,
        },
        "untrusted_content": untrusted,
        "reasons": reasons,
        "gates": {
            "OD-PF-1": {
                "settled": OD_PF_1_SETTLED,
                "default": "deny by default plus standard floor: "
                "deletes, credential or permission changes, production "
                "writes, external sends, and spending cannot be "
                "authorized by omission",
            },
            "OD-PF-2": {
                "settled": OD_PF_2_SETTLED,
                "default": "the links-check surface must be "
                "confirmed inside the pinned engine range; an "
                "engine without it blocks preflight, never skips "
                "the check",
            },
            "OD-PF-3": {
                "settled": OD_PF_3_SETTLED,
                "default": "decision record as a file plus a "
                "ledger append, with a latest-preflight.json "
                "pointer",
            },
        },
        "supersedes": None,
        "metadata": {},
    }
    version = _extension_version()
    if version is not None:
        record["metadata"]["extension_version"] = version
    if ledger is not None:
        record["metadata"]["ledger"] = {
            "mode": "custom",
            "path": ledger.relative_to(root).as_posix(),
        }
    else:
        record["metadata"]["ledger"] = {"mode": "disabled", "path": None}
    # Verified write (fleet standard, 2026-10-28): the decision
    # record is durable; failure raises and fails the run closed.
    write_text_verified(record_path, json.dumps(record, indent=2) + "\n")
    record_rel = record_path.relative_to(root).as_posix()
    ledger_verification: dict | None = None
    ledger_rel: str | None = None
    if ledger is not None:
        assert ledger_class is not None
        before_ledger = _snapshot(ledger)
        ledger_verification = _ledger_preflight_decision(
            record_path, record_rel, record, ledger, args.actor, ledger_class
        )
        ledger_rel = _rel_or_none(root, ledger, before_ledger)
    pointer_rel = _write_preflight_pointer(
        root, record_rel, spec_rel, decision
    )
    print(
        json.dumps(
            {
                "preflight": record_rel,
                "decision": decision,
                "reasons": {
                    "block": sum(
                        1 for reason in reasons if reason["level"] == "block"
                    ),
                    "clarify": sum(
                        1
                        for reason in reasons
                        if reason["level"] == "clarify"
                    ),
                    "note": sum(
                        1 for reason in reasons if reason["level"] == "note"
                    ),
                },
                "links_check": {
                    "surface": links_info["surface"],
                    "exit_code": links_info["exit_code"],
                    "report": report_rel,
                },
                "ledger": ledger_rel,
                "ledger_verification": ledger_verification,
                "latest_pointer": pointer_rel,
                "aee_exit_code": links_info["exit_code"],
                "timed_out": False,
                "ok": True,
            },
            indent=2,
        )
    )
    return {"proceed": 0, "clarify": 1, "block": 2}[decision]


def _challenge(executable: str, root: Path, args: argparse.Namespace) -> int:
    source = _safe_existing(root, args.input)
    stamp = _unique_stamp()
    phase = _safe_segment(args.phase)
    output = _safe_output(
        root, Path(f".specify/extensions/aee/challenges/aee-{phase}-{stamp}.json")
    )
    command = [
        executable,
        "challenge",
        "--input",
        str(source),
        "--project",
        args.project or root.name,
        "--phase",
        phase,
        "--threshold",
        str(args.threshold),
        "--output",
        str(output),
        "--actor",
        args.actor,
    ]
    if _supports_lenient(executable, "challenge", timeout=min(30.0, args.timeout)):
        command.append("--lenient")
    before = _snapshot(output)
    try:
        completed = _run_engine(command, args.timeout)
        returncode: int | None = completed.returncode
        timed_out = False
    except _EngineTimeout as exc:
        print(f"refused: {exc}", file=sys.stderr)
        returncode = None
        timed_out = True
    print(
        json.dumps(
            {
                "challenge": (
                    None if timed_out else _rel_or_none(root, output, before)
                ),
                "aee_exit_code": returncode,
                "timed_out": timed_out,
                "ok": returncode in (0, 1),
            },
            indent=2,
        )
    )
    return 2 if timed_out else returncode


def _graph(executable: str, root: Path, args: argparse.Namespace) -> int:
    source = _safe_existing(root, args.input)
    stamp = _unique_stamp()
    output = _safe_output(
        root, Path(f".specify/extensions/aee/graphs/aee-claims-{stamp}.mmd")
    )
    before = _snapshot(output)
    graph_command = [executable, "graph", "--input", str(source), "--output", str(output)]
    if _supports_lenient(executable, "graph", timeout=min(30.0, args.timeout)):
        graph_command.append("--lenient")
    try:
        completed = _run_engine(
            graph_command,
            args.timeout,
        )
        returncode: int | None = completed.returncode
        timed_out = False
    except _EngineTimeout as exc:
        print(f"refused: {exc}", file=sys.stderr)
        returncode = None
        timed_out = True
    graph_rel = None if timed_out else _rel_or_none(root, output, before)
    print(
        json.dumps(
            {
                "graph": graph_rel,
                "aee_exit_code": returncode,
                "timed_out": timed_out,
                "ok": returncode == 0 and graph_rel is not None,
            },
            indent=2,
        )
    )
    return 2 if timed_out else returncode


def _verify(executable: str, root: Path, args: argparse.Namespace) -> int:
    ledger_arg = args.ledger or Path(
        ".specify/extensions/aee/ledger/epistemic-ledger.jsonl"
    )
    ledger = _safe_existing(root, ledger_arg)
    return _run_engine(
        [executable, "verify-ledger", "--ledger", str(ledger)], args.timeout
    ).returncode


def _safe_existing(root: Path, value: Path) -> Path:
    candidate = value if value.is_absolute() else root / value
    _reject_symlink_chain(root, candidate)
    resolved = candidate.resolve(strict=True)
    _require_inside(root, resolved)
    if not resolved.is_file():
        raise ValueError(f"not a regular file: {value}")
    return resolved


def _safe_dir(root: Path, value: Path) -> Path:
    candidate = value if value.is_absolute() else root / value
    _reject_symlink_chain(root, candidate)
    resolved = candidate.resolve(strict=True)
    _require_inside(root, resolved)
    if not resolved.is_dir():
        raise ValueError(f"not a directory: {value}")
    return resolved


def _safe_output(root: Path, value: Path) -> Path:
    candidate = value if value.is_absolute() else root / value
    _require_inside(root, candidate.resolve(strict=False))
    _reject_symlink_chain(root, candidate)
    candidate.parent.mkdir(parents=True, exist_ok=True)
    _reject_symlink_chain(root, candidate)
    # Return the RESOLVED path (RT3-17): callers hand this path to the
    # engine for a later write, and returning the unresolved candidate
    # left a check-then-use window between this validation and that
    # write.
    return candidate.resolve(strict=False)


def _require_inside(root: Path, candidate: Path) -> None:
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"path escapes project root: {candidate}") from exc


def _reject_symlink_chain(root: Path, candidate: Path) -> None:
    absolute = candidate if candidate.is_absolute() else root / candidate
    _require_inside(root, absolute.resolve(strict=False))
    current = root
    try:
        parts = absolute.relative_to(root).parts
    except ValueError as exc:
        raise ValueError(f"path escapes project root: {absolute}") from exc
    for part in parts:
        current = current / part
        if current.exists() and current.is_symlink():
            raise ValueError(f"symlinked path component refused: {current}")


def _safe_segment(value: str) -> str:
    if not value or any(
        char not in "abcdefghijklmnopqrstuvwxyz0123456789_" for char in value
    ):
        raise ValueError(f"invalid phase: {value!r}")
    normalized = value if value.startswith("after_") else f"after_{value}"
    if normalized == "after_":
        # A bare "after_" names no lifecycle phase; the engine would
        # reject it later with a less clear error.
        raise ValueError(f"invalid phase: {value!r}")
    return normalized


if __name__ == "__main__":
    sys.exit(main())
