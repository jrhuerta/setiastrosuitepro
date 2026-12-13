"""Script commands (ops/commands.py, ops/command_runner.py): S1.8.

a) Every alias a CommandSpec lists (script help shows them) resolves to that spec.
b) run_command calls the tool once: a TypeError raised inside the tool is reported, not retried with
   other argument shapes (each retry ran the tool on the document again).

Both fixed in #165.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest


def test_every_listed_alias_resolves():
    from setiastro.saspro.ops import commands

    bad = {a: s.id for s in commands.COMMAND_REGISTRY.values() for a in s.aliases
           if (commands.get_spec(a) or SimpleNamespace(id=None)).id != s.id}
    assert not bad


def test_tool_error_runs_the_tool_once(monkeypatch):
    from setiastro.saspro.ops import command_runner, commands

    calls = []

    def tool(doc, preset):
        calls.append(1)
        raise TypeError("bug inside the tool")

    spec = commands.CommandSpec(id="s18_probe", name="probe", group="test")
    monkeypatch.setitem(commands.COMMAND_REGISTRY, "s18_probe", spec)
    monkeypatch.setattr(command_runner, "_load_callable", lambda spec, app_window=None: tool)
    monkeypatch.setattr(command_runner, "_resolve_target_doc", lambda ctx, **kw: object())
    with pytest.raises(command_runner.CommandError):
        command_runner.run_command(SimpleNamespace(app=None), "s18_probe", {})
    assert len(calls) == 1
