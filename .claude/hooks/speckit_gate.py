#!/usr/bin/env python3
"""Spec Kit command gate: guidance on /speckit-specify, spec gate on /speckit-plan.

Runs on PreToolUse(Skill) and UserPromptExpansion. Never blocks.
Contract: specs/002-principle-checks/contracts/hooks.md
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _common  # noqa: E402

COMMAND_RE = re.compile(r"speckit[-.](specify|plan)\b")
FEATURE_BRANCH_RE = re.compile(r"^(?:.*/)?[0-9]{3,}-")
PREFIX = "[AIDD チェック: branch]"


# ---------------------------------------------------------------- command detection

def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def detect_command(data: dict) -> str | None:
    """Return 'specify' / 'plan' / None. Known fields first, then any string value."""
    tool_input = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else {}
    for known in (tool_input.get("skill"), data.get("command_name")):
        if isinstance(known, str) and known:
            m = COMMAND_RE.fullmatch(known.lstrip("/"))
            return m.group(1) if m else None
    for text in _strings(data):
        m = COMMAND_RE.search(text)
        if m:
            return m.group(1)
    return None


# ---------------------------------------------------------------- specify guidance

NAMING_RULE = (
    "作業ブランチの命名規則は `<NNN>-<short-name>` です。NNN は対応する Issue 番号を 3 桁以上に"
    "ゼロ埋めした数字(#8 → 008、#11 → 011、#123 → 123)、short-name は作業内容を表す英小文字・"
    "数字・ハイフンの 2〜4 語です。仕様ディレクトリもブランチと同じ名前にします(CLAUDE.md「ブランチ」)。"
)


def _uncommitted_count(cwd: str) -> int:
    rc, out = _common.run_git(["status", "--porcelain"], cwd)
    return len([line for line in out.splitlines() if line.strip()]) if rc == 0 else 0


def specify_guidance(cwd: str) -> str:
    branch = _common.current_branch(cwd)
    default = _common.default_branch(cwd)
    if branch is None or branch == default:
        lines = [
            f"{PREFIX} 既定ブランチ({default})上で /speckit-specify が始まりました。"
            "憲章「ブランチ運用」により、作業はタスク単位のブランチで行います。",
            "1. 対応する GitHub Issue の番号を確認してください。分からない場合は、ブランチも仕様も"
            "作らずに運用者に Issue 番号を尋ねてください。",
            f"2. {NAMING_RULE}",
            "3. git 拡張の before_specify hook(speckit.git.feature)を実行するときは、"
            "`GIT_BRANCH_NAME=<NNN>-<short-name>` を指定し、仕様の作成では "
            "`SPECIFY_FEATURE_DIRECTORY=specs/<NNN>-<short-name>` を指定してください。",
            "4. 同名のブランチがすでにある場合は新しく作らず、既存ブランチに切り替える"
            "(拡張の `--allow-existing-branch`)か、別名にするかを運用者に確認してください。",
        ]
        count = _uncommitted_count(cwd)
        if count:
            lines.append(
                f"5. 未コミットの変更が {count} 件あります。ブランチを作る前に、扱い(コミットする・"
                "退避する・そのまま新しいブランチに持ち込む)を運用者に確認してください。")
        return "\n".join(lines)
    if FEATURE_BRANCH_RE.match(branch):
        return "\n".join([
            f"{PREFIX} 命名規則どおりの作業ブランチ({branch})上で /speckit-specify が始まりました。"
            "新しいブランチは作らず、現在のブランチを使ってください。",
            "git 拡張の before_specify hook(speckit.git.feature)は、"
            f"`GIT_BRANCH_NAME={branch}` と `--allow-existing-branch` を付けて実行するか、"
            "実行を省略してその理由を運用者に伝えてください。",
            f"仕様の作成では `SPECIFY_FEATURE_DIRECTORY=specs/{branch}` を指定してください。",
        ])
    return "\n".join([
        f"{PREFIX} 現在のブランチ({branch})は命名規則に合わないため、Issue との対応を辿れません。",
        NAMING_RULE,
        "続行してこのブランチを使うか、命名規則どおりのブランチを作るかを運用者に確認してください。"
        f"続行する場合は `GIT_BRANCH_NAME={branch}` と `--allow-existing-branch` を付け、"
        "新しいブランチを作らないでください。",
    ])


# ---------------------------------------------------------------- plan: spec gate

MARKER = "[NEEDS CLARIFICATION"
INLINE_CODE_RE = re.compile(r"(`+).+?\1")
FENCE_RE = re.compile(r"^\s*(```|~~~)")


def unresolved_markers(text: str) -> list[int]:
    """Line numbers with an unresolved marker outside code spans and code blocks."""
    lines = []
    in_block = False
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(line):
            in_block = not in_block
            continue
        if in_block:
            continue
        if MARKER in INLINE_CODE_RE.sub("", line):
            lines.append(number)
    return lines


def find_spec(cwd: str) -> Path | None:
    root = Path(_common.repo_root(cwd) or cwd)
    feature_json = root / ".specify" / "feature.json"
    try:
        feature_dir = json.loads(feature_json.read_text(encoding="utf-8")).get("feature_directory")
    except (OSError, ValueError, AttributeError):
        feature_dir = None
    if feature_dir:
        spec = (root / feature_dir / "spec.md")
        if spec.is_file():
            return spec
    branch = _common.current_branch(cwd)
    if branch:
        spec = root / "specs" / branch / "spec.md"
        if spec.is_file():
            return spec
    return None


def plan_gate(cwd: str, event: str) -> dict | None:
    spec = find_spec(cwd)
    if spec is None:
        message = ("[AIDD チェック: spec-gate] 対象機能の仕様を特定できないため、未解決の不明点を"
                   "確認できませんでした(.specify/feature.json も、現在のブランチ名と同名の "
                   "specs/ 配下のディレクトリも見つかりません)。対象の spec.md に未解決の "
                   "[NEEDS CLARIFICATION] が残っていないことを確認してください。")
        return _common.warn(message, event)
    lines = unresolved_markers(spec.read_text(encoding="utf-8"))
    if not lines:
        return None
    root = Path(_common.repo_root(cwd) or cwd)
    try:
        shown = spec.relative_to(root)
    except ValueError:
        shown = spec
    where = "、".join(f"{n} 行目" for n in lines)
    message = (
        f"[AIDD チェック: spec-gate] {shown} に未解決の [NEEDS CLARIFICATION] が {len(lines)} 件"
        f"残っています({where})。\n"
        "理由: 憲章 I とゲート 1(仕様)により、計画の前に不明点を解消します。\n"
        "対処: /speckit-clarify で解消してから /speckit-plan に進んでください。"
        "理由があって続行する場合は、その理由を plan.md の Constitution Check に記録してください。"
    )
    return _common.warn(message, event, context=message + "\nこの警告を運用者に伝え、続行するか確認してください。")


# ---------------------------------------------------------------- entry point

def evaluate(data: dict) -> dict | None:
    """Return the hook output for the given input, or None for no output."""
    command = detect_command(data)
    if command is None:
        return None
    event = data.get("hook_event_name") or "PreToolUse"
    cwd = data.get("cwd") or os.getcwd()
    if command == "specify":
        return _common.context(specify_guidance(cwd), event)
    return plan_gate(cwd, event)


def main() -> int:
    data = _common.read_input()
    result = evaluate(data)
    if result:
        _common.emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
