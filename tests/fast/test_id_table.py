"""Id table golden: every command-id spelling that SAS Pro knows → where each resolver sends it today.

Saved shortcuts, bundles, workflows and .sas projects store ids as they were typed or saved (R7), so a
change in where a spelling resolves silently re-routes a user's saved work. S2.1 merges these tables
into one `canonical_command_id()`; this golden proves the merge re-routes nothing, or names what it does.

Spellings come from: command_ids.COMMAND_ID_ALIASES (keys and targets), ops/commands.ALIASES,
CommandSpec ids and aliases (COMMAND_REGISTRY), ToolSpec ids and aliases, and the History Explorer label table.
Resolvers: command_ids.normalize_command_id, ops.commands.get_spec, ops.tool_registry.resolve,
history_explorer._command_id_for_step_label.

Re-record: SASPRO_UPDATE_GOLDEN=1 pytest tests/fast/test_id_table.py, then log the change in
tests/GOLDEN_LOG.md.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

GOLDEN = Path(__file__).parent / "golden" / "id_table.json"


def _load_all_specs():
    """Importing tool_cores registers every image tool's ToolSpec (TOOL_MODULES)."""
    import importlib
    from setiastro.saspro import tool_cores
    for name in tool_cores.TOOL_MODULES:
        importlib.import_module(f"setiastro.saspro.tool_specs.{name}")


def _spellings() -> set[str]:
    from setiastro.saspro import command_ids, history_explorer
    from setiastro.saspro.ops import commands
    from setiastro.saspro.ops.tool_registry import TOOLS
    _load_all_specs()
    out: set[str] = set()
    out |= set(command_ids.COMMAND_ID_ALIASES) | set(command_ids.COMMAND_ID_ALIASES.values())
    out |= set(commands.ALIASES) | set(commands.ALIASES.values())
    for spec in commands.COMMAND_REGISTRY.values():
        out.add(spec.id)
        out |= set(spec.aliases)
    for spec in TOOLS.values():
        out.add(spec.id)
        out |= set(spec.aliases)
    out |= set(history_explorer._NAME_TO_COMMAND_ID) | set(history_explorer._NAME_TO_COMMAND_ID.values())
    return {s for s in out if isinstance(s, str) and s}


def _table() -> dict[str, dict[str, str | None]]:
    from setiastro.saspro import command_ids, history_explorer
    from setiastro.saspro.ops import commands
    from setiastro.saspro.ops.tool_registry import resolve

    def safe(fn):
        try:
            return fn()
        except Exception as e:                       # a resolver that raises is a result too
            return f"!{type(e).__name__}"

    table = {}
    for s in sorted(_spellings()):
        spec = safe(lambda: commands.get_spec(s))
        tool = safe(lambda: resolve(s))
        table[s] = {
            "normalize": safe(lambda: command_ids.normalize_command_id(s)),
            "command_spec": spec if isinstance(spec, str) or spec is None else spec.id,
            "tool_spec": tool if isinstance(tool, str) or tool is None else tool.id,
            "history_label": safe(lambda: history_explorer._command_id_for_step_label(s)),
        }
    return table


# Migrated tools with no CommandSpec in ops/commands.py; S2.5 builds theirs from the ToolSpec.
_S2_5_TOOLS = {"levels", "pedestal", "rgb_align", "satchroma", "clahe", "texture_clarity"}


def _pending(s: str, exp: dict, got: dict) -> bool:
    """A change a fix on our branch makes on purpose, accepted until it merges and the golden is re-recorded.
    Every changed column must match one rule; a spelling that already resolved never moves.

    S2.1 (canonical_command_id): a column that did not resolve (None, or normalize handing the spelling
    back unchanged) now resolves, to the same id as the new normalize answer.
    S2.5 (scripts reach registry tools): command_spec None → the ToolSpec that owns the spelling, for a
    migrated tool that had no CommandSpec.
    """
    key = s.strip().lower()
    new = got.get("normalize")
    for col in exp:
        if exp[col] == got[col]:
            continue
        s21 = (bool(new) and new != key and got[col] == new
               and (exp[col] is None or (col == "normalize" and exp[col] == key)))
        s25 = (col == "command_spec" and exp[col] is None and got[col] in _S2_5_TOOLS
               and got[col] == got.get("tool_spec"))
        if not (s21 or s25):
            return False
    return True


def test_every_spelling_resolves_where_it_did():
    table = _table()
    if os.environ.get("SASPRO_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(json.dumps(table, indent=1, sort_keys=True) + "\n")
    expected = json.loads(GOLDEN.read_text())
    gone = sorted(set(expected) - set(table))
    added = sorted(set(table) - set(expected))
    moved = {s: (expected[s], table[s]) for s in set(expected) & set(table)
             if expected[s] != table[s] and not _pending(s, expected[s], table[s])}
    assert not gone, f"spellings no longer known anywhere (saved ids may stop resolving): {gone}"
    assert not moved, f"spellings now resolve elsewhere: {dict(sorted(moved.items())[:10])}"
    assert not added, f"new spellings (re-record and log them): {added}"


def test_known_conflicts_are_still_there():
    """Conflicts S2.1 must resolve on purpose. When one disappears, update PLAN.md S2.1."""
    from setiastro.saspro import command_ids
    from setiastro.saspro.ops.tool_registry import TOOLS
    _load_all_specs()
    # 'histogram' is the histogram viewer in command_ids, but Levels lists it as an alias (F-D12).
    assert command_ids.normalize_command_id("histogram") != "levels"
    assert "histogram" in TOOLS["levels"].aliases
