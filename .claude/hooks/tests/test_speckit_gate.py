"""Tests for .claude/hooks/speckit_gate.py (T012: specify, T024: plan)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOOKS_DIR))

import speckit_gate  # noqa: E402

GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd, env=GIT_ENV, check=True, capture_output=True, text=True,
    )


def skill_input(cwd, skill, args=""):
    return {"hook_event_name": "PreToolUse", "tool_name": "Skill", "cwd": cwd,
            "tool_input": {"skill": skill, "args": args}}


def expansion_input(cwd, command, args=""):
    return {"hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
            "command_name": command, "command_args": args, "cwd": cwd,
            "prompt": f"/{command} {args}".strip()}


def ctx(result):
    return result["hookSpecificOutput"]["additionalContext"]


class GateTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = unittest.mock.patch.dict(os.environ, GIT_ENV, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.repo = self.tmp.name
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "init")


class SpecifyTest(GateTestBase):
    # (a) command detection independent of field names
    def test_detects_specify_from_skill_and_expansion(self):
        for data in (skill_input(self.repo, "speckit-specify"),
                     expansion_input(self.repo, "speckit-specify"),
                     {"hook_event_name": "PreToolUse", "cwd": self.repo,
                      "tool_input": {"name": "speckit.specify"}}):
            with self.subTest(data=data):
                self.assertIsNotNone(speckit_gate.evaluate(data))

    def test_args_mentioning_plan_do_not_change_command(self):
        result = speckit_gate.evaluate(
            skill_input(self.repo, "speckit-specify", "after this run speckit-plan"))
        self.assertIn("Issue", ctx(result))

    # (b) default branch guidance
    def test_default_branch_guidance(self):
        result = speckit_gate.evaluate(skill_input(self.repo, "speckit-specify"))
        text = ctx(result)
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        for needle in ("Issue 番号", "<NNN>-<short-name>", "3 桁", "GIT_BRANCH_NAME",
                       "SPECIFY_FEATURE_DIRECTORY"):
            self.assertIn(needle, text)
        self.assertNotIn("permissionDecision", result["hookSpecificOutput"])

    def test_expansion_event_name_is_echoed(self):
        result = speckit_gate.evaluate(expansion_input(self.repo, "speckit-specify"))
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "UserPromptExpansion")

    # (c) conforming work branch: reuse current branch
    def test_conforming_branch_reuses_current_branch(self):
        git(self.repo, "switch", "-q", "-c", "011-principle-checks")
        text = ctx(speckit_gate.evaluate(skill_input(self.repo, "speckit-specify")))
        self.assertIn("GIT_BRANCH_NAME=011-principle-checks", text)
        self.assertIn("--allow-existing-branch", text)
        self.assertIn("SPECIFY_FEATURE_DIRECTORY=specs/011-principle-checks", text)

    # (d) non-conforming branch
    def test_nonconforming_branch_asks_operator(self):
        git(self.repo, "switch", "-q", "-c", "my-topic")
        text = ctx(speckit_gate.evaluate(skill_input(self.repo, "speckit-specify")))
        self.assertIn("命名規則に合わない", text)
        self.assertIn("運用者", text)

    # (e) unrelated commands
    def test_other_commands_produce_no_output(self):
        for data in (skill_input(self.repo, "speckit-tasks"),
                     skill_input(self.repo, "code-review"),
                     expansion_input(self.repo, "help")):
            with self.subTest(data=data):
                self.assertIsNone(speckit_gate.evaluate(data))

    # (f) uncommitted changes on default branch
    def test_uncommitted_changes_are_reported(self):
        Path(self.repo, "a.txt").write_text("x")
        Path(self.repo, "b.txt").write_text("y")
        text = ctx(speckit_gate.evaluate(skill_input(self.repo, "speckit-specify")))
        self.assertIn("未コミットの変更が 2 件", text)

    # (g) existing branch handling is part of the guidance
    def test_existing_branch_guidance(self):
        text = ctx(speckit_gate.evaluate(skill_input(self.repo, "speckit-specify")))
        self.assertIn("同名のブランチ", text)
        self.assertIn("別名", text)

    # (h) non-main default branch
    def test_trunk_default_branch(self):
        git(self.repo, "switch", "-q", "-c", "trunk")
        git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        text = ctx(speckit_gate.evaluate(skill_input(self.repo, "speckit-specify")))
        self.assertIn("GIT_BRANCH_NAME", text)
        self.assertIn("trunk", text)

    def test_script_end_to_end(self):
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "speckit_gate.py")],
            input=json.dumps(skill_input(self.repo, "speckit-specify")),
            capture_output=True, text=True, env=GIT_ENV)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("GIT_BRANCH_NAME", json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"])


MARKER = "[NEEDS " + "CLARIFICATION"
UNRESOLVED_SPEC = f"""# Spec

- **FR-001**: 認証方式は {MARKER}: OAuth か SSO か]。
- 本文中の `{MARKER}]` はコード表記なので数えない。

```text
{MARKER}: コードブロックの中も数えない]
```

- **FR-002**: 保持期間は {MARKER}: 期間未定]。
"""
RESOLVED_SPEC = f"# Spec\n\n- 仕様ゲートは `{MARKER}]` が残っていたら警告する。\n"


class PlanGateTest(GateTestBase):
    def write_spec(self, feature_dir, text):
        path = Path(self.repo, feature_dir, "spec.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_feature_json(self, feature_dir):
        path = Path(self.repo, ".specify", "feature.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"feature_directory": feature_dir}))

    # (a) feature.json selects the spec
    def test_feature_json_selects_spec(self):
        self.write_spec("specs/003-a", UNRESOLVED_SPEC)
        self.write_spec("specs/011-b", RESOLVED_SPEC)
        git(self.repo, "switch", "-q", "-c", "011-b")
        self.write_feature_json("specs/003-a")
        result = speckit_gate.evaluate(skill_input(self.repo, "speckit-plan"))
        self.assertIn("specs/003-a/spec.md", result["systemMessage"])

    # (b) fallback: spec directory named after the branch
    def test_branch_name_fallback(self):
        self.write_spec("specs/011-b", UNRESOLVED_SPEC)
        git(self.repo, "switch", "-q", "-c", "011-b")
        result = speckit_gate.evaluate(expansion_input(self.repo, "speckit-plan"))
        self.assertIn("specs/011-b/spec.md", result["systemMessage"])
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "UserPromptExpansion")

    # (c) unresolved markers reported with line numbers and remedies
    def test_reports_unresolved_lines(self):
        self.write_spec("specs/011-b", UNRESOLVED_SPEC)
        self.write_feature_json("specs/011-b")
        result = speckit_gate.evaluate(skill_input(self.repo, "speckit-plan"))
        message = result["systemMessage"]
        context = result["hookSpecificOutput"]["additionalContext"]
        for text in (message, context):
            self.assertIn("spec-gate", text)
            self.assertIn("2 件", text)
            self.assertIn("3 行目", text)
            self.assertIn("10 行目", text)
            self.assertIn("/speckit-clarify", text)
            self.assertIn("Constitution Check", text)

    # (d) code spans and code blocks are ignored, including this feature's real spec
    def test_code_is_ignored(self):
        self.assertEqual(speckit_gate.unresolved_markers(RESOLVED_SPEC), [])
        self.assertEqual(speckit_gate.unresolved_markers(UNRESOLVED_SPEC), [3, 10])
        real_spec = HOOKS_DIR.parent.parent / "specs" / "002-principle-checks" / "spec.md"
        self.assertEqual(speckit_gate.unresolved_markers(real_spec.read_text(encoding="utf-8")), [])

    # (e) no output when resolved
    def test_no_output_when_resolved(self):
        self.write_spec("specs/011-b", RESOLVED_SPEC)
        self.write_feature_json("specs/011-b")
        self.assertIsNone(speckit_gate.evaluate(skill_input(self.repo, "speckit-plan")))

    # (f) feature not identified
    def test_feature_not_identified(self):
        result = speckit_gate.evaluate(skill_input(self.repo, "speckit-plan"))
        self.assertIn("特定できない", result["systemMessage"])

    # (g) never blocks
    def test_never_blocks(self):
        self.write_spec("specs/011-b", UNRESOLVED_SPEC)
        self.write_feature_json("specs/011-b")
        result = speckit_gate.evaluate(skill_input(self.repo, "speckit-plan"))
        self.assertNotIn("permissionDecision", result["hookSpecificOutput"])
        self.assertNotIn("decision", result)

    def test_works_from_subdirectory(self):
        self.write_spec("specs/011-b", UNRESOLVED_SPEC)
        self.write_feature_json("specs/011-b")
        sub = Path(self.repo, "specs")
        result = speckit_gate.evaluate(skill_input(str(sub), "speckit-plan"))
        self.assertIn("2 件", result["systemMessage"])


if __name__ == "__main__":
    unittest.main()
