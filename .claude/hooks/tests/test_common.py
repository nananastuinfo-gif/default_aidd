"""Tests for .claude/hooks/_common.py (T007)."""

import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOOKS_DIR))

import _common  # noqa: E402

# Isolate tests from the user's global git config (e.g. init.defaultBranch).
GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd, env=GIT_ENV, check=True, capture_output=True, text=True,
    )


def make_repo(tmp, branch="main"):
    git(tmp, "init", "-q", "-b", branch)
    git(tmp, "commit", "-q", "--allow-empty", "-m", "init")
    return tmp


class SplitCommandsTest(unittest.TestCase):
    def test_splits_on_operators(self):
        parts = _common.split_commands("a 1 && b 2 || c; d | e & f")
        self.assertEqual([p[0] for p in parts], ["a", "b", "c", "d", "e", "f"])

    def test_splits_on_unquoted_newline(self):
        parts = _common.split_commands("git status\ngit push -f")
        self.assertEqual(parts, [["git", "status"], ["git", "push", "-f"]])

    def test_does_not_split_inside_quotes(self):
        parts = _common.split_commands('echo "a && b; c" && git commit -m "x\ny"')
        self.assertEqual(parts, [["echo", "a && b; c"], ["git", "commit", "-m", "x\ny"]])

    def test_heredoc_message_stays_in_one_token(self):
        cmd = "git commit -m \"$(cat <<'EOF'\nsubject\n\nbody\nEOF\n)\""
        parts = _common.split_commands(cmd)
        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0][:3], ["git", "commit", "-m"])
        self.assertIn("body", parts[0][3])

    def test_unbalanced_quote_falls_back_to_whitespace_split(self):
        parts = _common.split_commands('git push -f "oops')
        self.assertEqual(parts[0][:3], ["git", "push", "-f"])


class StripPrefixesTest(unittest.TestCase):
    def test_strips_wrappers_and_env_assignments(self):
        cases = {
            "timeout 30 git push -f": ["git", "push", "-f"],
            "time git status": ["git", "status"],
            "nice -n 5 rm -rf d": ["rm", "-rf", "d"],
            "nohup git push": ["git", "push"],
            "env A=1 B=2 git push": ["git", "push"],
            "A=1 git push": ["git", "push"],
            "sudo -u x rm -r d": ["rm", "-r", "d"],
            "command rm -r d": ["rm", "-r", "d"],
        }
        for cmd, expected in cases.items():
            with self.subTest(cmd=cmd):
                self.assertEqual(_common.strip_prefixes(_common.split_commands(cmd)[0]), expected)


class ParseGitTest(unittest.TestCase):
    def test_returns_subcommand_and_args(self):
        self.assertEqual(_common.parse_git(["git", "push", "-f"]), ("push", ["-f"], None))

    def test_skips_global_options_and_reads_dash_c_dir(self):
        sub, args, cwd = _common.parse_git(
            ["git", "-C", "repo", "-c", "a=b", "--no-pager", "push", "--force"])
        self.assertEqual((sub, args, cwd), ("push", ["--force"], "repo"))

    def test_not_git(self):
        self.assertIsNone(_common.parse_git(["echo", "git", "push"]))


class IterCommandsTest(unittest.TestCase):
    def test_tracks_cd_and_git_dash_c(self):
        items = list(_common.iter_commands("cd sub && git -C x status && ls", "/base"))
        self.assertEqual(items[0][1], "/base/sub")
        self.assertEqual(items[1][0][:2], ["git", "-C"])
        self.assertEqual(items[1][1], "/base/sub")
        self.assertEqual(items[2][1], "/base/sub")


class GitInfoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env_patch = unittest.mock.patch.dict(os.environ, GIT_ENV, clear=True)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def test_current_branch(self):
        repo = make_repo(self.tmp.name, "011-x")
        self.assertEqual(_common.current_branch(repo), "011-x")

    def test_default_branch_from_origin_head(self):
        repo = make_repo(self.tmp.name)
        git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.assertEqual(_common.default_branch(repo), "trunk")

    def test_default_branch_from_init_config(self):
        repo = make_repo(self.tmp.name)
        git(repo, "config", "init.defaultBranch", "develop")
        self.assertEqual(_common.default_branch(repo), "develop")

    def test_default_branch_fallback_main(self):
        repo = make_repo(self.tmp.name, "work")
        self.assertEqual(_common.default_branch(repo), "main")

    def test_not_a_repo(self):
        self.assertIsNone(_common.current_branch(self.tmp.name))


if __name__ == "__main__":
    unittest.main()
