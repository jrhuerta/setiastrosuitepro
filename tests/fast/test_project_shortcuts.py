"""A .sas project stores shortcuts the way ShortcutManager.save_shortcuts does (S1.9).

ProjectWriter.write skipped shortcuts that were not shown yet, stored the clamped on-screen pos() instead
of the intended _desired_pos, and kept the canvas's home-corner growth in the numbers.

xfail (not strict) until the fix merges upstream; on the fix branch it XPASSes.
"""
from __future__ import annotations

import json
import zipfile

import pytest


class _Chip:
    def __init__(self, cid, pos, desired=None, visible=True):
        from PyQt6.QtCore import QPoint
        self.command_id = cid
        self._pos = QPoint(*pos)
        self._desired_pos = QPoint(*desired) if desired else None
        self._visible = visible

    def pos(self):
        return self._pos

    def isVisible(self):
        return self._visible

    def text(self):
        return self.command_id

    def _load_preset(self):
        return None


class _Manager:
    def __init__(self, widgets, shift=(0, 0)):
        from PyQt6.QtCore import QPoint
        self.widgets = widgets
        self._shift = QPoint(*shift)

    def _home_offset(self):
        return self._shift


@pytest.mark.xfail(strict=False, reason="S1.9: .sas save drops hidden chips, stores pos() and the home shift")
def test_project_keeps_every_shortcut_where_it_was_placed(tmp_path):
    from setiastro.saspro.project_io import ProjectWriter

    sc = _Manager({
        "a": _Chip("stat_stretch", (5, 5), desired=(300, 200)),     # clamped on screen
        "b": _Chip("curves", (40, 50), visible=False),                # not shown yet
        "c": _Chip("abe", (130, 120)),                                 # canvas grew by (100, 100)
    }, shift=(100, 100))
    path = tmp_path / "p.sas"
    ProjectWriter.write(str(path), docs=[], shortcuts=sc, compress=False)
    with zipfile.ZipFile(path) as z:
        got = {e["id"]: (e["x"], e["y"]) for e in json.loads(z.read("shortcuts.json"))}
    assert got == {"a": (200, 100), "b": (0, 0), "c": (30, 20)}
