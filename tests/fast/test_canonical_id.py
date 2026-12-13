"""One command id for every caller (S2.1): command_ids.canonical_command_id.

The GUI, saved shortcuts, bundles, scripts and History all resolve ids. Before S2.1 each read its own
table, so 42 spellings worked in one place and failed in another. canonical_command_id reads
COMMAND_ID_ALIASES first, then the script aliases (ops/commands.py) and the History labels.

The tool-layer aliases (tool_specs/*) are command-line words and stay out (user, D14): a drop or bundle
step named "stretch" or "wb" must not start running a tool. "histogram" stays the histogram viewer in
the GUI and Levels on the command line.

xfail (not strict) until S2.1 merges upstream; on the S2 branch these XPASS.
"""
from __future__ import annotations

import pytest

S2_1 = pytest.mark.xfail(strict=False, reason="S2.1: canonical_command_id not upstream yet")


def _pairs():
    """(spelling, target, table) for every GUI-side table."""
    from setiastro.saspro import command_ids
    from setiastro.saspro.ops import commands
    out = [(k, v, "COMMAND_ID_ALIASES") for k, v in command_ids.COMMAND_ID_ALIASES.items()]
    out += [(k, v, "ops.ALIASES") for k, v in commands.ALIASES.items()]
    for spec in commands.COMMAND_REGISTRY.values():
        out += [(a, spec.id, f"CommandSpec {spec.id}") for a in spec.aliases]
    out += [(k, v, "History labels") for k, v in command_ids.HISTORY_LABEL_COMMAND_IDS.items()]
    return out


def _tool_specs():
    import importlib
    from setiastro.saspro import tool_cores
    from setiastro.saspro.ops.tool_registry import TOOLS
    for name in tool_cores.TOOL_MODULES:
        importlib.import_module(f"setiastro.saspro.tool_specs.{name}")
    return TOOLS


@S2_1
def test_every_table_agrees_with_canonical():
    from setiastro.saspro.command_ids import canonical_command_id as canon
    wrong = [(s, t, where, canon(s), canon(t)) for s, t, where in _pairs() if canon(s) != canon(t)]
    assert not wrong, f"a spelling and its own target resolve apart: {wrong[:10]}"


@S2_1
def test_normalize_is_canonical():
    from setiastro.saspro.command_ids import canonical_command_id, normalize_command_id
    for s, t, _ in _pairs():
        assert normalize_command_id(s) == canonical_command_id(s)
        assert normalize_command_id(t) == canonical_command_id(t)


@S2_1
def test_cli_words_never_reach_another_tool():
    from setiastro.saspro.command_ids import canonical_command_id as canon
    wrong = []
    for spec in _tool_specs().values():
        for a in spec.aliases:
            got = canon(a)
            if got not in (a.strip().lower(), canon(spec.id)):
                wrong.append((a, spec.id, got))
    assert not wrong, f"a ToolSpec alias resolves to a different GUI id: {wrong}"


@S2_1
@pytest.mark.parametrize("word", ["stretch", "wb", "halo", "hdr", "clarity", "curve", "morph", "dse", "histogram"])
def test_cli_words_stay_out_of_the_gui(word):
    from setiastro.saspro.command_ids import canonical_command_id
    assert canonical_command_id(word) == word


@S2_1
def test_histogram_is_the_viewer_in_the_gui_and_levels_on_the_command_line():
    from setiastro.saspro.command_ids import canonical_command_id
    from setiastro.saspro.ops.tool_registry import resolve
    _tool_specs()
    assert canonical_command_id("histogram") == "histogram"
    assert resolve("histogram").id == "levels"


@S2_1
@pytest.mark.parametrize("spelling,cid", [
    ("bn", "background_neutral"), ("stat stretch", "stat_stretch"), ("statstretch", "stat_stretch"),
    ("pixelmath", "pixel_math"), ("adbe", "abe"), ("nbx", "nbextract"), ("axiom", "syqon_starless"),
    ("aberration_ai", "aberrationai"), ("cosmicclarity", "cosmic_clarity"), ("  Stat_Stretch ", "stat_stretch"),
])
def test_spellings_that_one_table_knew_now_resolve_everywhere(spelling, cid):
    from setiastro.saspro.command_ids import canonical_command_id
    assert canonical_command_id(spelling) == cid


@S2_1
def test_history_explorer_reads_the_shared_label_table():
    from setiastro.saspro import command_ids, history_explorer
    assert history_explorer._NAME_TO_COMMAND_ID is command_ids.HISTORY_LABEL_COMMAND_IDS
