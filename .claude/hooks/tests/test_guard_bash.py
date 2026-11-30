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


def dummy_values():
    """Dummy credentials assembled at runtime so this file itself is not detected."""
    return {
        "秘密鍵": "-----BEGIN " + "RSA PRIVATE" + " KEY-----",
        "AWS アクセスキー ID": "AK" + "IA" + "ABCDEFGHIJKLMNOP",
        "GitHub トークン": "gh" + "p_" + "a1B2" * 9,
        "GitHub トークン(fine-grained)": "github" + "_pat_" + "x" * 82,
        "Anthropic API キー": "sk-" + "ant-" + "api03-" + "Z" * 30,
        "OpenAI API キー": "sk-" + "proj-" + "Q" * 30,
        "Slack トークン": "xo" + "xb-" + "1234567890-abcdefghij",
        "Google API キー": "AI" + "za" + "S" * 35,
        "認証情報の代入": "api_key = " + '"' + "k" * 24 + '"',
    }


class SecretTest(RepoTestBase):
    def stage(self, name, content):
        path = Path(self.repo, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        git(self.repo, "add", name)

    # (a) each pattern is denied
    def test_denies_each_secret_kind(self):
        for kind, value in dummy_values().items():
            with self.subTest(kind=kind):
                self.stage("conf.txt", f"line1\nvalue: {value}\n")
                result = self.run_guard("git commit -m x")
                self.assertEqual(decision(result), "deny")
                self.assertIn(kind, reason(result))

    # (b) reason contents, value is not echoed
    def test_reason_has_location_and_no_value(self):
        value = dummy_values()["GitHub トークン"]
        self.stage("src/app.py", f"a = 1\nb = 2\ntoken_value = {value}\n")
        text = reason(self.run_guard("git commit -m x"))
        for needle in ("secret", "src/app.py:3", "GitHub トークン", "憲章 VI", "Secret-Check-Skip:"):
            self.assertIn(needle, text)
        self.assertNotIn(value, text)
        self.assertNotIn(value[:12], text)

    # (c) -a includes unstaged tracked changes
    def test_all_flag_scans_unstaged_tracked_changes(self):
        self.stage("conf.txt", "clean\n")
        git(self.repo, "commit", "-q", "-m", "add conf")
        Path(self.repo, "conf.txt").write_text("clean\n" + dummy_values()["AWS アクセスキー ID"] + "\n")
        self.assertIsNone(decision(self.run_guard("git commit -m x")))
        self.assertEqual(decision(self.run_guard("git commit -am x")), "deny")
        self.assertEqual(decision(self.run_guard("git commit --all -m x")), "deny")

    # (d) skip trailer allows the commit (-m and HEREDOC)
    def test_skip_trailer_allows_commit(self):
        self.stage("conf.txt", dummy_values()["Slack トークン"] + "\n")
        self.assertIsNone(decision(self.run_guard(
            'git commit -m "add fixture" -m "Secret-Check-Skip: テスト用のダミー値"')))
        heredoc = ("git commit -m \"$(cat <<'EOF'\nadd fixture\n\n"
                   "Secret-Check-Skip: テスト用のダミー値\nEOF\n)\"")
        self.assertIsNone(decision(self.run_guard(heredoc)))

    # (e) empty skip reason is not accepted
    def test_empty_skip_reason_is_denied(self):
        self.stage("conf.txt", dummy_values()["Slack トークン"] + "\n")
        self.assertEqual(decision(self.run_guard(
            'git commit -m "x" -m "Secret-Check-Skip:   "')), "deny")

    # (f) short examples and deletions are not denied
    def test_examples_and_deletions_are_allowed(self):
        self.stage("README.md", "Set your key like sk-xxxx or ghp_xxxx.\npassword = \"short\"\n")
        self.assertIsNone(decision(self.run_guard("git commit -m docs")))
        git(self.repo, "commit", "-q", "-m", "docs")
        self.stage("old.txt", dummy_values()["Google API キー"] + "\n")
        git(self.repo, "commit", "-q", "-m", "old", "--no-verify")
        Path(self.repo, "old.txt").write_text("")
        git(self.repo, "add", "old.txt")
        self.assertIsNone(decision(self.run_guard("git commit -m remove")))

    # (g) git -C <dir> commit scans that repository
    def test_dash_c_scans_target_repo(self):
        sub = Path(self.repo, "nested")
        sub.mkdir()
        git(sub, "init", "-q", "-b", "011-nested")
        Path(sub, "k.txt").write_text(dummy_values()["AWS アクセスキー ID"] + "\n")
        git(sub, "add", "k.txt")
        self.assertIsNone(decision(self.run_guard("git commit -m x")))
        self.assertEqual(decision(self.run_guard("git -C nested commit -m x")), "deny")

    # (h) git cannot run -> ask, saying the check could not run
    def test_git_failure_asks(self):
        with unittest.mock.patch.object(guard_bash._common, "run_git", return_value=(127, "")):
            result = self.run_guard("git commit -m x")
        self.assertEqual(decision(result), "ask")
        self.assertIn("実行できませんでした", reason(result))

    # T036: `git add` earlier in the same command line is taken into account
    def write(self, name, content):
        Path(self.repo, name).write_text(content, encoding="utf-8")

    def test_add_new_file_then_commit_is_denied(self):
        self.write("conf.txt", dummy_values()["GitHub トークン"] + "\n")
        self.assertEqual(decision(self.run_guard("git add conf.txt && git commit -m x")), "deny")

    def test_add_all_then_commit_is_denied(self):
        self.write("conf.txt", dummy_values()["GitHub トークン"] + "\n")
        for add in ("git add -A", "git add .", "git add --all"):
            with self.subTest(add=add):
                self.assertEqual(decision(self.run_guard(f"{add} && git commit -m x")), "deny")

    def test_add_tracked_modification_then_commit_is_denied(self):
        self.stage("conf.txt", "clean\n")
        git(self.repo, "commit", "-q", "-m", "add conf")
        self.write("conf.txt", "clean\n" + dummy_values()["Slack トークン"] + "\n")
        self.assertEqual(decision(self.run_guard("git add -u && git commit -m x")), "deny")

    def test_add_other_path_does_not_scan_unrelated_file(self):
        self.write("a.txt", "clean\n")
        self.write("b.txt", dummy_values()["GitHub トークン"] + "\n")
        self.assertIsNone(decision(self.run_guard("git add a.txt && git commit -m x")))

    def test_irreversible_still_asks_without_commit(self):
        self.stage("conf.txt", dummy_values()["Slack トークン"] + "\n")
        self.assertEqual(decision(self.run_guard("git push -f")), "ask")


class MainCommitTest(RepoTestBase):
    branch = "main"

    def warning(self, result):
        self.assertIsNotNone(result)
        self.assertNotIn("permissionDecision", result.get("hookSpecificOutput", {}))
        return result["systemMessage"], result["hookSpecificOutput"]["additionalContext"]

    # (a) warn on the default branch, without a permission decision
    def test_warns_on_default_branch(self):
        message, context = self.warning(self.run_guard("git commit --allow-empty -m x"))
        for text in (message, context):
            self.assertIn("main-commit", text)
            self.assertIn("git switch -c <NNN>-<short-name>", text)
            self.assertIn("ブランチ運用", text)

    # (b) quiet on a work branch
    def test_quiet_on_work_branch(self):
        git(self.repo, "switch", "-q", "-c", "011-work")
        self.assertIsNone(self.run_guard("git commit --allow-empty -m x"))

    # (c) default branch taken from origin/HEAD
    def test_uses_origin_head_for_default_branch(self):
        git(self.repo, "switch", "-q", "-c", "trunk")
        git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.assertIsNotNone(self.run_guard("git commit --allow-empty -m x"))
        git(self.repo, "switch", "-q", "main")
        self.assertIsNone(self.run_guard("git commit --allow-empty -m x"))

    # (d) secret wins over the warning
    def test_secret_wins_over_warning(self):
        Path(self.repo, "k.txt").write_text(dummy_values()["AWS アクセスキー ID"] + "\n")
        git(self.repo, "add", "k.txt")
        self.assertEqual(decision(self.run_guard("git commit -m x")), "deny")

    # T036: message wording (quickstart 2-9)
    def test_message_wording_matches_claude_md(self):
        message, _ = self.warning(self.run_guard("git commit --allow-empty -m x"))
        self.assertIn("憲章", message)
        self.assertIn("3 桁以上", message)

    # T036: branch changes earlier in the same command line (quickstart 2-10)
    def test_switch_create_then_commit_does_not_warn(self):
        self.assertIsNone(self.run_guard("git switch -c 011-x && git commit --allow-empty -m x"))
        self.assertIsNone(self.run_guard("git checkout -b 011-y && git commit --allow-empty -m x"))

    def test_switch_to_default_then_commit_warns(self):
        git(self.repo, "switch", "-q", "-c", "011-work")
        self.assertIsNotNone(self.run_guard("git switch main && git commit --allow-empty -m x"))
        self.assertIsNotNone(self.run_guard("git checkout main && git commit --allow-empty -m x"))

    def test_non_commit_commands_do_not_warn(self):
        self.assertIsNone(self.run_guard("git status"))
        self.assertIsNone(self.run_guard("git log --oneline -1"))


if __name__ == "__main__":
    unittest.main()
