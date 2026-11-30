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


if __name__ == "__main__":
    unittest.main()
