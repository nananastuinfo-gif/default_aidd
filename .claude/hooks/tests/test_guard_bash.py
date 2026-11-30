"""Tests for .claude/hooks/guard_bash.py (T015 irreversible, T018 secret, T022 main-commit)."""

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

import guard_bash  # noqa: E402

GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd, env=GIT_ENV, check=True, capture_output=True, text=True,
    )


def bash_input(command, cwd):
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": cwd,
            "tool_input": {"command": command}}


def decision(result):
    if not result:
        return None
    return result.get("hookSpecificOutput", {}).get("permissionDecision")


def reason(result):
    return result["hookSpecificOutput"]["permissionDecisionReason"]


class RepoTestBase(unittest.TestCase):
    """Each test runs in a fresh repo on a work branch (so main-commit stays quiet)."""

    branch = "011-work"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = unittest.mock.patch.dict(os.environ, GIT_ENV, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.repo = self.tmp.name
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "init")
        if self.branch != "main":
            git(self.repo, "switch", "-q", "-c", self.branch)

    def run_guard(self, command):
        return guard_bash.evaluate(bash_input(command, self.repo))


class IrreversibleTest(RepoTestBase):
    ASK = [
        "git push --force",
        "git push origin main --force",
        "git push -f",
        "git push --force-with-lease",
        "git push origin +main",
        "git -C . push --force",
        "git branch -d x",
        "git branch -D x",
        "git branch --delete x",
        "git push origin --delete x",
        "git push origin :x",
        "gh pr merge 12",
        "rm -r d",
        "rm -rf d",
        "rm -R d",
        "rm --recursive d",
        "git reset --hard",
        "git clean -fd",
        "git checkout -- .",
        "git checkout .",
        "git restore a.txt",
        "git stash drop",
        "git stash clear",
        "cd x && git push -f",
    ]
    ALLOW = [
        "git status",
        "git commit --allow-empty -m x",
        "git push",
        "git push -u origin 011-x",
        "rm a.txt",
        "git restore --staged a.txt",
        "git checkout 011-x",
        'echo "git push -f"',
    ]

    def test_asks_for_irreversible_operations(self):
        for command in self.ASK:
            with self.subTest(command=command):
                result = self.run_guard(command)
                self.assertEqual(decision(result), "ask")
                text = reason(result)
                self.assertIn("irreversible", text)
                self.assertIn("憲章 VI", text)

    def test_does_not_ask_for_everyday_operations(self):
        for command in self.ALLOW:
            with self.subTest(command=command):
                self.assertNotEqual(decision(self.run_guard(command)), "ask")

    def test_reason_names_the_operation_kind(self):
        self.assertIn("force push", reason(self.run_guard("git push -f")))
        self.assertIn("PR のマージ", reason(self.run_guard("gh pr merge 1")))
        self.assertIn("再帰的な削除", reason(self.run_guard("rm -rf d")))

    def test_non_bash_input_is_ignored(self):
        self.assertIsNone(guard_bash.evaluate({"tool_name": "Read", "tool_input": {}}))

    def test_script_end_to_end(self):
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "guard_bash.py")],
            input=json.dumps(bash_input("git push -f", self.repo)),
            capture_output=True, text=True, env=GIT_ENV)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")


if __name__ == "__main__":
    unittest.main()
