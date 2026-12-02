"""Shared test configuration.

The runner installs missing dependencies by default (engine runtime,
evaluator extension). Tests must never reach the network or build
environments by accident, so automatic installation is disabled for
every runner subprocess (they inherit os.environ) unless a test opts
back in explicitly, as tests/test_provisioning.py does.

This module also hosts the shared stub `aee` engine factory. The
hermetic runner tests (test_draft_claims, test_evaluator_required,
test_lane_outcomes, test_p5_vocabulary, test_preflight,
test_provisioning, test_rt3_remediation, test_runner) each define
their own stub engine *script* — the shapes legitimately diverge per
file (realigned vs legacy assessments, links-aware preflight stubs,
ledger-aware stubs) — but the plumbing that installs a script as an
executable `aee` on PATH and builds the subprocess environment around
it is identical, so it lives here exactly once. A change to the
install/env mechanics lands in one place; a change to an engine
*shape* stays in the file that models that shape.
"""
from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

os.environ["SPECKIT_AEE_AUTO_INSTALL"] = "0"

# The stub engines are POSIX shebang scripts; on Windows they cannot
# be executed directly, so every stub-driven test carries this mark.
requires_posix_stub = pytest.mark.skipif(
    sys.platform == "win32",
    reason="stub aee is executed via a POSIX shebang script",
)


def install_stub_aee(tmp_path: Path, script: str, **env_vars: str) -> dict:
    """Install `script` as the stub `aee` executable for one test.

    Writes the script to ``tmp_path / "stub-bin" / "aee"``, marks it
    executable, and returns a copy of the current environment with
    that directory prepended to PATH and `env_vars` applied. The
    script text itself (the engine shape being modelled) stays with
    the calling test module.
    """
    bin_dir = tmp_path / "stub-bin"
    bin_dir.mkdir(exist_ok=True)
    stub = bin_dir / "aee"
    stub.write_text(script, encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env.update(env_vars)
    return env


def write_stub_command(bin_dir: Path, name: str, source: str) -> None:
    """An executable `name` on PATH that runs `source` with this Python.

    The launcher variant used by tests/test_provisioning.py, whose
    stubs must also work where a shebang script cannot be executed
    directly: the source lands in ``<name>_impl.py`` beside a small
    platform launcher that invokes it with the current interpreter.
    """
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / f"{name}_impl.py"
    script.write_text(source, encoding="utf-8")
    if os.name == "nt":
        (bin_dir / f"{name}.cmd").write_text(
            f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8"
        )
    else:
        launcher = bin_dir / name
        launcher.write_text(
            f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8"
        )
        launcher.chmod(0o755)
