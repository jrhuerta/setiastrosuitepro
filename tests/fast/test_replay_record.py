"""One way to record an edit for Replay (S2.3a): ops.apply_result.record_replay_command.

Replay Last Action reads the main window's `_last_headless_command` slot; the replay list and History
Explorer read `_headless_history`. `remember_last_headless_command` sets both. Before S2.3a about 40
places wrote the slot directly, so those edits were missing from the list, and some edits were
recorded twice. Now every tool calls record_replay_command once per edit.

The only direct writes left are the main window's own method and the temporary swap that replays a
list entry through the "last action" code (saved and restored around the call).

xfail (not strict) until S2.3a merges upstream; on the S2 branch these XPASS.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

S2_3A = pytest.mark.xfail(strict=False, reason="S2.3a: record_replay_command not upstream yet")

SLOT = "_last_headless_command"

# (file relative to the package, enclosing function) allowed to assign the slot directly.
ALLOWED = {
    ("gui/main_window.py", "remember_last_headless_command"),   # the writer itself
    ("gui/main_window.py", "__init__"),                          # initial None
    ("gui/main_window.py", "replay_headless_history_entry_on_base"),   # save / restore swap
    ("subwindow.py", "_replay_history_index"),                   # save / restore swap
    ("ops/apply_result.py", "record_replay_command"),            # fallback for a bare run context
}


def _package_dir() -> Path:
    import setiastro.saspro as pkg
    return Path(pkg.__file__).parent


def _direct_writes():
    """(file, function, line) for every `x._last_headless_command = …` and setattr(x, "_last_…", …)."""
    root = _package_dir()
    found = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        if rel.startswith(("translations/", "tests/")):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]

        def owner(line):
            best = None
            for f in funcs:
                if f.lineno <= line <= f.end_lineno and (best is None or f.lineno > best.lineno):
                    best = f
            return best.name if best else "<module>"

        for node in ast.walk(tree):
            targets = []
            if isinstance(node, ast.Assign):
                targets = node.targets
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
                targets = [node.target]
            hit = any(isinstance(t, ast.Attribute) and t.attr == SLOT for t in targets)
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "setattr"
                    and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value == SLOT):
                hit = True
            if hit:
                found.append((rel, owner(node.lineno), node.lineno))
    return found


@S2_3A
def test_no_tool_writes_the_replay_slot_directly():
    stray = [f"{f}:{line} in {fn}()" for f, fn, line in _direct_writes() if (f, fn) not in ALLOWED]
    assert not stray, "write the record with record_replay_command(owner, id, preset, label):\n" + "\n".join(stray)


class _Main:
    def __init__(self):
        self.calls = []
        self._last_headless_command = None

    def remember_last_headless_command(self, command_id, preset=None, description=""):
        self.calls.append((command_id, dict(preset or {}), description))
        self._last_headless_command = {"command_id": command_id, "preset": dict(preset or {})}


class _Child:
    def __init__(self, parent):
        self._parent = parent

    def parent(self):
        return self._parent


def _record():
    from setiastro.saspro.ops import apply_result
    fn = getattr(apply_result, "record_replay_command", None)
    if fn is None:
        pytest.xfail("record_replay_command not in this checkout")
    return fn


@S2_3A
def test_record_walks_up_to_the_main_window_and_records_once():
    record = _record()
    main = _Main()
    dialog = _Child(_Child(main))
    preset = {"amount": 0.5}
    assert record(dialog, "remove_green", preset, "Remove Green") is True
    assert main.calls == [("remove_green", {"amount": 0.5}, "Remove Green")]
    preset["amount"] = 9.0                       # the record holds a copy
    assert main._last_headless_command["preset"] == {"amount": 0.5}


@S2_3A
def test_record_sets_the_slot_on_a_bare_context():
    record = _record()

    class Ctx:
        _last_headless_command = None

    ctx = Ctx()
    assert record(ctx, "levels", {"black": 0.1}) is True
    assert ctx._last_headless_command == {"command_id": "levels", "preset": {"black": 0.1}}


@S2_3A
def test_record_without_a_window_records_nothing():
    record = _record()
    assert record(None, "levels", {}) is False
    assert record(object(), "levels", {}) is False
