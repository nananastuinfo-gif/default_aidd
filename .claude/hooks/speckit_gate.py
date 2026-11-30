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
    return None


def main() -> int:
    data = _common.read_input()
    result = evaluate(data)
    if result:
        _common.emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
