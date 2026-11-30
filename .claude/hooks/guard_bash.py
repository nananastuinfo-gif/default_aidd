#!/usr/bin/env python3
"""PreToolUse(Bash) guard: irreversible / secret / main-commit checks.

Strongest action wins: deny (secret) > ask (irreversible) > warn (main-commit).
Contract: specs/002-principle-checks/contracts/hooks.md
"""

from __future__ import annotations

import os
import re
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


# ---------------------------------------------------------------- secret

SECRET_PATTERNS = [
    ("秘密鍵", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")),
    ("AWS アクセスキー ID", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("GitHub トークン", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b")),
    ("GitHub トークン(fine-grained)", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{82}\b")),
    ("Anthropic API キー", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI API キー", re.compile(r"\bsk-(?!ant-)(?:proj-)?[A-Za-z0-9_\-]{20,}")),
    ("Slack トークン", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("Google API キー", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("認証情報の代入", re.compile(
        r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|access[_-]?key)\w*[\"']?\s*[:=]\s*"
        r"[\"'][^\"'\s]{16,}[\"']")),
]
SKIP_RE = re.compile(r"^\s*Secret-Check-Skip:[ \t]*(\S.*)$", re.MULTILINE)
# git commit options that take a separate value
COMMIT_OPTS_WITH_VALUE = {"-m", "--message", "-F", "--file", "-C", "--reuse-message",
                          "-c", "--reedit-message", "--author", "--date", "-t", "--template",
                          "--fixup", "--squash", "--trailer", "--cleanup", "--pathspec-from-file"}


class CheckError(Exception):
    """The check itself could not run."""


def parse_commit(args: list[str], cwd: str) -> tuple[bool, list[str], list[str]]:
    """Return (all_flag, messages, pathspecs) for `git commit` arguments."""
    all_flag = False
    messages: list[str] = []
    paths: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            paths.extend(args[i + 1:])
            break
        if a in ("-a", "--all"):
            all_flag = True
        elif a in ("-m", "--message"):
            if i + 1 < len(args):
                messages.append(args[i + 1])
            i += 1
        elif a.startswith("--message="):
            messages.append(a.split("=", 1)[1])
        elif a in ("-F", "--file") or a.startswith("--file="):
            name = a.split("=", 1)[1] if "=" in a else (args[i + 1] if i + 1 < len(args) else "")
            if "=" not in a:
                i += 1
            try:
                messages.append(Path(cwd, name).read_text(encoding="utf-8"))
            except OSError:
                pass
        elif a in COMMIT_OPTS_WITH_VALUE or a.split("=", 1)[0] in COMMIT_OPTS_WITH_VALUE and "=" in a:
            if "=" not in a:
                i += 1
        elif a.startswith("-") and not a.startswith("--"):
            cluster = a[1:]
            if "a" in cluster.split("m", 1)[0]:
                all_flag = True
            if "m" in cluster:
                rest = cluster.split("m", 1)[1]
                if rest:
                    messages.append(rest)
                elif i + 1 < len(args):
                    messages.append(args[i + 1])
                    i += 1
        elif not a.startswith("-"):
            paths.append(a)
        i += 1
    return all_flag, messages, paths


def _added_lines(diff: str):
    """Yield (path, line_number, text) for added lines of a unified diff (-U0)."""
    path = None
    line_no = 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            target = line[4:]
            path = target[2:] if target.startswith("b/") else None
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            line_no = int(m.group(1)) if m else 0
        elif line.startswith("+") and path:
            yield path, line_no, line[1:]
            line_no += 1


def parse_add(args: list[str]) -> tuple[bool, list[str]]:
    """Return (include_untracked, pathspecs) for `git add` arguments.

    An empty pathspec list means "the whole working tree" (-A / -u without paths).
    """
    include_untracked = True
    paths: list[str] = []
    for a in args:
        if a in ("-u", "--update"):
            include_untracked = False
        elif a == "--":
            continue
        elif not a.startswith("-"):
            paths.append(a)
    return include_untracked, paths


def _untracked_lines(cwd: str, paths: list[str]):
    rc, out = _common.run_git(["ls-files", "--others", "--exclude-standard", "-z", "--", *paths], cwd)
    if rc != 0:
        raise CheckError("git ls-files を実行できませんでした")
    for name in filter(None, out.split("\0")):
        try:
            text = Path(cwd, name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            yield name, number, line


def find_secrets(cwd: str, all_flag: bool, paths: list[str],
                 adds: list[tuple[bool, list[str]]] = ()) -> list[tuple[str, int, str]]:
    """Scan what the commit will contain: staged changes, plus changes that `-a`,
    commit pathspecs, or earlier `git add` in the same command line will include."""
    diff_args = ["diff", "--no-color", "--no-ext-diff", "-U0"]
    rc, staged = _common.run_git([*diff_args, "--cached"], cwd)
    if rc != 0:
        raise CheckError("git diff --cached を実行できませんでした")
    diffs = [staged]
    unstaged_specs = []
    if all_flag or paths:
        unstaged_specs.append(paths)
    unstaged_specs.extend(add_paths for _untracked, add_paths in adds)
    for spec in unstaged_specs:
        rc, unstaged = _common.run_git([*diff_args, "--", *spec], cwd)
        if rc != 0:
            raise CheckError("git diff を実行できませんでした")
        diffs.append(unstaged)
    lines = [item for diff in diffs for item in _added_lines(diff)]
    for include_untracked, add_paths in adds:
        if include_untracked:
            lines.extend(_untracked_lines(cwd, add_paths))
    found = []
    seen = set()
    for path, line_no, text in lines:
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(text) and (path, line_no, kind) not in seen:
                seen.add((path, line_no, kind))
                found.append((path, line_no, kind))
    return found


def secret_reason(found: list[tuple[str, int, str]]) -> str:
    lines = [f"- {path}:{line_no} {kind}" for path, line_no, kind in found[:20]]
    if len(found) > 20:
        lines.append(f"- ほか {len(found) - 20} 件")
    return (
        "[AIDD チェック: secret] コミットされる変更に、認証情報らしい文字列が見つかりました"
        "(値は表示しません)。\n" + "\n".join(lines) + "\n"
        "理由: 憲章 VI により、機密情報(認証情報など)をコミットに含めてはなりません。\n"
        "対処: 該当箇所を削除し、環境変数や .gitignore 対象のファイルに移してから、"
        "ステージし直してコミットしてください。\n"
        "外し方: テスト用のダミー値などの誤検知なら、運用者に確認したうえで、コミットメッセージに "
        "`Secret-Check-Skip: <理由>` の行を含めてください(理由は履歴に残ります)。"
    )


def check_error_reason(detail: str) -> str:
    return (
        f"[AIDD チェック: secret] 機密情報のチェックを実行できませんでした({detail})。\n"
        "理由: 憲章 VI(機密情報)を確認できないまま、コミットを進めることになります。\n"
        "対処: 変更に認証情報が含まれていないことを確認してから承認してください。"
        "git が使えるか、作業ディレクトリが正しいかも確認してください。"
    )


# ---------------------------------------------------------------- entry point

def evaluate(data: dict) -> dict | None:
    """Return the hook output for a PreToolUse(Bash) input, or None for no output."""
    if data.get("tool_name") != "Bash":
        return None
    command = (data.get("tool_input") or {}).get("command") or ""
    cwd = data.get("cwd") or os.getcwd()

    irreversible = []
    secrets: list[tuple[str, int, str]] = []
    errors: list[str] = []
    on_default: list[str] = []
    # The hook runs before the whole command line, so state changes made earlier in
    # the same line (branch switches, `git add`) are predicted per repository.
    predicted_branch: dict[str, str] = {}
    pending_adds: dict[str, list[tuple[bool, list[str]]]] = {}
    for tokens, cmd_cwd in _common.iter_commands(command, cwd):
        kind = irreversible_kind(tokens)
        if kind:
            irreversible.append((kind, " ".join(tokens)))
        parsed = _common.parse_git(tokens)
        if not parsed:
            continue
        sub, args, dash_c = parsed
        repo_cwd = _common.git_cwd(cmd_cwd, dash_c)
        if sub in ("switch", "checkout"):
            target = branch_target(sub, args, repo_cwd)
            if target:
                predicted_branch[repo_cwd] = target
        elif sub == "add":
            pending_adds.setdefault(repo_cwd, []).append(parse_add(args))
        elif sub == "commit":
            branch = predicted_branch.get(repo_cwd) or _common.current_branch(repo_cwd)
            if branch and branch == _common.default_branch(repo_cwd):
                on_default.append(branch)
            all_flag, messages, paths = parse_commit(args, repo_cwd)
            if any(SKIP_RE.search(m) for m in messages):
                continue
            try:
                secrets.extend(find_secrets(repo_cwd, all_flag, paths,
                                            pending_adds.get(repo_cwd, [])))
            except CheckError as exc:
                errors.append(str(exc))

    if secrets:
        return _common.deny(secret_reason(secrets))
    if errors:
        return _common.ask(check_error_reason(errors[0]))
    if irreversible:
        kind, cmd = irreversible[0]
        return _common.ask(irreversible_reason(kind, cmd))
    if on_default:
        message = main_commit_message(on_default[0])
        return _common.warn(message, context=message + "\nこの警告を運用者に伝えてください。")
    return None


def branch_target(sub: str, args: list[str], cwd: str) -> str | None:
    """Branch that `git switch` / `git checkout` will move to, or None if unknown."""
    create_flags = {"switch": {"-c", "-C", "--create", "--force-create"},
                    "checkout": {"-b", "-B"}}[sub]
    for i, a in enumerate(args):
        if a in create_flags and i + 1 < len(args):
            return args[i + 1]
    if "--" in args or "--detach" in args:
        return None
    positionals = [a for a in args if not a.startswith("-")]
    if len(positionals) != 1:
        return None
    name = positionals[0]
    if sub == "switch":
        return name
    rc, _ = _common.run_git(["rev-parse", "--verify", "--quiet", f"refs/heads/{name}"], cwd)
    return name if rc == 0 else None


def main_commit_message(branch: str) -> str:
    return (
        f"[AIDD チェック: main-commit] 既定ブランチ({branch})上でコミットしようとしています"
        "(コミットは止めません)。\n"
        "理由: 憲章「開発ワークフローと品質ゲート」のブランチ運用により、作業はタスク単位のブランチで"
        f"行います。{branch} への反映は GitHub のブランチ保護で拒否されます。\n"
        "対処: 作業ブランチを作って移ってください: `git switch -c <NNN>-<short-name>`"
        "(NNN は Issue 番号を 3 桁以上にゼロ埋め)。すでにコミットした場合の移し方は CLAUDE.md「ブランチ」を参照してください。"
    )


def main() -> int:
    data = _common.read_input()
    result = evaluate(data)
    if result:
        _common.emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
