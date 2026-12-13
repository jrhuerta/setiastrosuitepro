"""Scripts reach every migrated tool (S2.5).

Six tools moved to the tool layer without a CommandSpec in ops/commands.py, so
ctx.run_command("levels") raised "Unknown command_id". get_spec now builds their
CommandSpec from the ToolSpec, and run_command commits through run_core_on_document,
the path a drop uses.

xfail (not strict) until S2.5 merges upstream; on the S2 branch these XPASS.
"""
from __future__ import annotations

import numpy as np
import pytest

S2_5 = pytest.mark.xfail(strict=False, reason="S2.5: scripts cannot call registry tools without a CommandSpec")
TOOLS_WITHOUT_COMMAND_SPEC = ["levels", "pedestal", "rgb_align", "satchroma", "clahe", "texture_clarity"]


class _Doc:
    def __init__(self, img):
        self.image = img
        self.metadata = {}
        self.edits = []

    def apply_edit(self, img, metadata=None, step_name=None):
        self.edits.append((img, dict(metadata or {}), step_name))
        self.image = img


class _Ctx:
    app = None

    def __init__(self, doc):
        self._doc = doc
        self.lines = []

    def active_document(self):
        return self._doc

    def log(self, msg):
        self.lines.append(msg)


def _image():
    rng = np.random.default_rng(1)
    yy, xx = np.mgrid[0:96, 0:128].astype(np.float32)
    base = 0.05 + 0.3 * xx / 128 + rng.normal(0, 0.01, (96, 128)).astype(np.float32)
    img = np.stack([base, base * 0.9, base * 1.1], -1)
    for y, x in rng.integers(8, 88, size=(25, 2)):
        img[y - 1:y + 2, x - 1:x + 2] += 0.6           # a few stars for the tools that look for them
    return np.clip(img, 0, 1).astype(np.float32)


@S2_5
@pytest.mark.parametrize("tool", TOOLS_WITHOUT_COMMAND_SPEC)
def test_script_finds_the_tool(tool):
    from setiastro.saspro.ops.commands import get_spec
    spec = get_spec(tool)
    assert spec is not None and spec.id == tool


@S2_5
@pytest.mark.parametrize("tool", TOOLS_WITHOUT_COMMAND_SPEC)
def test_script_runs_the_tool_once_as_one_undo_step(tool):
    from setiastro.saspro.ops.command_runner import run_command
    doc = _Doc(_image())
    run_command(_Ctx(doc), tool, {})
    assert len(doc.edits) == 1
    img, meta, _ = doc.edits[0]
    assert img.shape == (96, 128, 3) and img.dtype == np.float32
    assert meta.get("command_id") == tool


def test_cli_words_do_not_become_script_commands():
    """'stretch' is Statistical Stretch's command-line word; scripts keep their own table (D14)."""
    from setiastro.saspro.ops.commands import get_spec
    assert get_spec("stretch") is None
