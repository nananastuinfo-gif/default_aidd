#!/usr/bin/env python3
"""PreToolUse(Bash) guard: irreversible / secret / main-commit checks.

Strongest action wins: deny (secret) > ask (irreversible) > warn (main-commit).
Contract: specs/002-principle-checks/contracts/hooks.md
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _common  # noqa: E402


# ---------------------------------------------------------------- irreversible

def _short_flags(args: list[str]) -> str:
    """Concatenate single-dash flag clusters before `--` (e.g. -rf -> 'rf')."""
    chars = []
    for a in args:
        if a == "--":
            break
        if a.startswith("-") and not a.startswith("--") and len(a) > 1:
            chars.append(a[1:])
    return "".join(chars)


def _long_flags(args: list[str]) -> set[str]:
    flags = set()
    for a in args:
        if a == "--":
            break
        if a.startswith("--"):
            flags.add(a.split("=", 1)[0])
    return flags


def _positionals(args: list[str]) -> list[str]:
    return [a for a in args if not a.startswith("-")]


def irreversible_kind(tokens: list[str]) -> str | None:
    """Return a description of the irreversible operation, or None."""
    if not tokens:
        return None
    name = os.path.basename(tokens[0])
    args = tokens[1:]
    short, long_ = _short_flags(args), _long_flags(args)

    if name == "rm":
        if "r" in short or "R" in short or "--recursive" in long_:
            return "再帰的な削除(rm -r)"
        return None

    if name == "gh":
        if args[:2] == ["pr", "merge"]:
            return "PR のマージ(gh pr merge)"
        return None

    parsed = _common.parse_git(tokens)
    if not parsed:
        return None
    sub, gargs, _ = parsed
    short, long_ = _short_flags(gargs), _long_flags(gargs)
    pos = _positionals(gargs)

    if sub == "push":
        if long_ & {"--force", "--force-with-lease", "--force-if-includes"} or "f" in short \
                or any(p.startswith("+") for p in pos):
            return "force push(git push --force)"
        if "--delete" in long_ or "d" in short or any(p.startswith(":") and len(p) > 1 for p in pos):
            return "リモートブランチの削除(git push --delete)"
    elif sub == "branch":
        if "--delete" in long_ or "d" in short or "D" in short:
            return "ブランチの削除(git branch -d/-D)"
    elif sub == "reset":
        if "--hard" in long_:
            return "作業内容の破棄(git reset --hard)"
    elif sub == "clean":
        if "--force" in long_ or "f" in short:
            return "未追跡ファイルの削除(git clean -f)"
    elif sub == "checkout":
        if "--" in gargs or "." in gargs or "--force" in long_ or "f" in short:
            return "作業内容の破棄(git checkout -- <path>)"
    elif sub == "restore":
        staged = "--staged" in long_ or "S" in short
        worktree = "--worktree" in long_ or "W" in short
        if not staged or worktree:
            return "作業内容の破棄(git restore)"
    elif sub == "stash":
        if pos[:1] in (["drop"], ["clear"]):
            return f"退避した変更の削除(git stash {pos[0]})"
    return None


def irreversible_reason(kind: str, command: str) -> str:
    return (
        f"[AIDD チェック: irreversible] 取り消しが困難な操作です: {kind}。\n"
        f"コマンド: {command}\n"
        "理由: 憲章 VI により、取り消しが困難な操作は実行前に運用者の明示的な確認が必要です。\n"
        "対処: 対象と影響を確認し、問題なければ承認してください。不要なら拒否してください"
        "(CLAUDE.md「自動チェックの一覧」)。"
    )


# ---------------------------------------------------------------- entry point

def evaluate(data: dict) -> dict | None:
    """Return the hook output for a PreToolUse(Bash) input, or None for no output."""
    if data.get("tool_name") != "Bash":
        return None
    command = (data.get("tool_input") or {}).get("command") or ""
    cwd = data.get("cwd") or os.getcwd()

    irreversible = []
    for tokens, _cwd in _common.iter_commands(command, cwd):
        kind = irreversible_kind(tokens)
        if kind:
            irreversible.append((kind, " ".join(tokens)))

    if irreversible:
        kind, cmd = irreversible[0]
        return _common.ask(irreversible_reason(kind, cmd))
    return None


def main() -> int:
    data = _common.read_input()
    result = evaluate(data)
    if result:
        _common.emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
