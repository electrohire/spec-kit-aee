"""Skill freshness: .github/skills copies must match their commands.

Each packaged skill at .github/skills/speckit-aee-<op>/SKILL.md is a
rendering of commands/speckit.aee.<op>.md (SKA-03). The rendering is
exactly:

- front matter: the command's quoted `description` becomes the
  skill's plain `description`, and the skill adds `name`
  (speckit-aee-<op>), a fixed `compatibility` line, and a fixed
  `metadata` block (author ElectroHire, source extension:aee);
- body: a `# Aee <Title> Skill` heading is inserted at the top;
- body: command placeholders `__SPECKIT_COMMAND_<X>__` render as
  `/speckit-<x>` (underscores to hyphens, lowercased) — except a
  placeholder immediately followed by `` `: ``, which the packaged
  copies carry verbatim (the shared "same prerequisites and engine
  provisioning rules as ..." sentence in draft-claims, gaps, and
  review);
- body: extension-relative `docs/...` references render with the
  installed prefix `.specify/extensions/aee/docs/...`.

Anything beyond that transformation is drift: an edit to a command
file that never reached its packaged skill copy (or the reverse)
fails here instead of shipping silently. The comparison is on body
content modulo exactly this transformation, with trailing blank
lines ignored.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
COMMANDS = ROOT / "commands"
SKILLS = ROOT / ".github" / "skills"

COMPATIBILITY = "Requires spec-kit project structure with .specify/ directory"
METADATA = {"author": "ElectroHire", "source": "extension:aee"}

_PLACEHOLDER = re.compile(r"__SPECKIT_COMMAND_([A-Z_]+)__(?!`:)")
_DOCS_REF = re.compile(r"(?<![\w/.-])docs/")


def _split(text: str) -> tuple[dict, str]:
    lines = text.splitlines()
    assert lines[0] == "---", "file must open with a front-matter fence"
    end = lines.index("---", 1)
    front = yaml.safe_load("\n".join(lines[1:end]))
    body = "\n".join(lines[end + 1 :])
    return front, body


def _render_body(command_body: str, op: str) -> str:
    body = _PLACEHOLDER.sub(
        lambda m: "/speckit-" + m.group(1).lower().replace("_", "-"),
        command_body,
    )
    body = _DOCS_REF.sub(".specify/extensions/aee/docs/", body)
    title = op.replace("-", " ").title()
    return f"# Aee {title} Skill\n\n" + body.lstrip("\n")


def _operations() -> list[str]:
    return sorted(
        path.name[len("speckit.aee.") : -len(".md")]
        for path in COMMANDS.glob("speckit.aee.*.md")
    )


def test_every_command_has_exactly_one_aee_skill_copy() -> None:
    packaged = sorted(
        path.name[len("speckit-aee-") :]
        for path in SKILLS.glob("speckit-aee-*")
        if path.is_dir()
    )
    assert packaged == _operations()


def test_skill_copies_match_command_sources() -> None:
    for op in _operations():
        command_text = (COMMANDS / f"speckit.aee.{op}.md").read_text(
            encoding="utf-8"
        )
        skill_text = (SKILLS / f"speckit-aee-{op}" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        command_front, command_body = _split(command_text)
        skill_front, skill_body = _split(skill_text)
        assert skill_front == {
            "name": f"speckit-aee-{op}",
            "description": command_front["description"],
            "compatibility": COMPATIBILITY,
            "metadata": METADATA,
        }, op
        assert skill_body.lstrip("\n").rstrip() == _render_body(
            command_body, op
        ).rstrip(), op
