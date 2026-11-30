#!/usr/bin/env python3
"""PreToolUse(Bash) guard: irreversible / secret / main-commit checks.

Contract: specs/002-principle-checks/contracts/hooks.md
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _common  # noqa: E402


def evaluate(data: dict) -> dict | None:
    """Return the hook output for a PreToolUse(Bash) input, or None for no output."""
    return None


def main() -> int:
    data = _common.read_input()
    result = evaluate(data)
    if result:
        _common.emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
