"""Shared helpers for the AIDD Claude Code hooks (python3 standard library only).

See specs/002-principle-checks/contracts/hooks.md for the hook contract.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from typing import Iterator

SEPARATORS = {"&&", "||", ";", "|", "&", "|&", ";;"}
WRAPPERS = {"time", "nohup", "command", "builtin", "exec"}
# wrapper -> options that take a separate value
WRAPPERS_WITH_OPTS = {
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "nice": {"-n", "--adjustment"},
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U"},
    "stdbuf": {"-i", "-o", "-e"},
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"},
}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path",
                       "--config-env", "--super-prefix"}


# ---------------------------------------------------------------- input/output

def read_input() -> dict:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    return json.loads(raw)


def emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def ask(reason: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "ask",
                                   "permissionDecisionReason": reason}}


def deny(reason: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def warn(message: str, event: str = "PreToolUse", context: str | None = None) -> dict:
    """Non-blocking warning: shown to the operator and passed to Claude Code."""
    return {"systemMessage": message,
            "hookSpecificOutput": {"hookEventName": event,
                                   "additionalContext": context or message}}


def context(text: str, event: str) -> dict:
    """Guidance for Claude Code only (no permission decision)."""
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


# ---------------------------------------------------------------- command parsing

def _newlines_to_semicolons(command: str) -> str:
    """Replace newlines that are outside quotes with ';' so they act as separators."""
    out = []
    quote = None
    escaped = False
    for ch in command:
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\" and quote != "'":
            out.append(ch)
            escaped = True
            continue
        if quote:
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "\n":
            out.append(" ; ")
            continue
        out.append(ch)
    return "".join(out)


def _tokenize(command: str) -> list[str]:
    lexer = shlex.shlex(_newlines_to_semicolons(command), posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def split_commands(command: str) -> list[list[str]]:
    """Split a shell command line into simple commands (lists of tokens)."""
    try:
        tokens = _tokenize(command)
    except ValueError:  # unbalanced quotes etc.
        tokens = command.replace("\n", " ; ").split()
    parts: list[list[str]] = []
    current: list[str] = []
    for tok in tokens:
        if tok in SEPARATORS:
            if current:
                parts.append(current)
            current = []
        else:
            current.append(tok)
    if current:
        parts.append(current)
    return parts


def _is_assignment(tok: str) -> bool:
    name, sep, _ = tok.partition("=")
    return bool(sep) and name.replace("_", "a").isalnum() and not name[0].isdigit()


def strip_prefixes(tokens: list[str]) -> list[str]:
    """Drop leading env assignments and wrapper commands (timeout, sudo, env, ...)."""
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if _is_assignment(tok):
            i += 1
        elif tok in WRAPPERS:
            i += 1
        elif tok in WRAPPERS_WITH_OPTS:
            opts = WRAPPERS_WITH_OPTS[tok]
            i += 1
            while i < n and tokens[i].startswith("-"):
                i += 2 if tokens[i] in opts else 1
            if tok == "timeout" and i < n:
                i += 1  # duration
            if tok == "env":
                while i < n and _is_assignment(tokens[i]):
                    i += 1
        else:
            break
    return tokens[i:]


def parse_git(tokens: list[str]):
    """Return (subcommand, args, dash_c_dir) for a git command, or None."""
    tokens = strip_prefixes(tokens)
    if not tokens or os.path.basename(tokens[0]) != "git":
        return None
    i = 1
    cwd = None
    while i < len(tokens) and tokens[i].startswith("-"):
        tok = tokens[i]
        if tok in GIT_OPTS_WITH_VALUE:
            if tok == "-C" and i + 1 < len(tokens):
                cwd = tokens[i + 1] if cwd is None else os.path.join(cwd, tokens[i + 1])
            i += 2
        else:
            i += 1
    if i >= len(tokens):
        return ("", [], cwd)
    return (tokens[i], tokens[i + 1:], cwd)


def iter_commands(command: str, cwd: str) -> Iterator[tuple[list[str], str]]:
    """Yield (tokens, effective_cwd) per simple command, following `cd <dir>`."""
    current = cwd
    for tokens in split_commands(command):
        stripped = strip_prefixes(tokens)
        if stripped and stripped[0] == "cd":
            target = stripped[1] if len(stripped) > 1 else os.path.expanduser("~")
            current = os.path.normpath(os.path.join(current, os.path.expanduser(target)))
            yield stripped, current
            continue
        yield stripped, current


def git_cwd(base: str, dash_c: str | None) -> str:
    if not dash_c:
        return base
    return os.path.normpath(os.path.join(base, os.path.expanduser(dash_c)))


# ---------------------------------------------------------------- git helpers

def run_git(args: list[str], cwd: str) -> tuple[int, str]:
    try:
        proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                              timeout=5)
    except (OSError, subprocess.SubprocessError):
        return (127, "")
    return (proc.returncode, proc.stdout)


def current_branch(cwd: str) -> str | None:
    rc, out = run_git(["symbolic-ref", "--short", "-q", "HEAD"], cwd)
    return out.strip() or None if rc == 0 else None


def default_branch(cwd: str) -> str:
    rc, out = run_git(["symbolic-ref", "-q", "refs/remotes/origin/HEAD"], cwd)
    if rc == 0 and out.strip():
        return out.strip().removeprefix("refs/remotes/origin/")
    rc, out = run_git(["config", "--get", "init.defaultBranch"], cwd)
    if rc == 0 and out.strip():
        return out.strip()
    return "main"


def repo_root(cwd: str) -> str | None:
    rc, out = run_git(["rev-parse", "--show-toplevel"], cwd)
    return out.strip() or None if rc == 0 else None
