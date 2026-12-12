"""Saved shortcuts load back (stage tier; S2.2 groundwork). argv: <result json>

Writes Shortcuts/v2 and Shortcuts/v1 entries into the sandboxed settings, one per command-id spelling
a user's settings may hold (every registered id, plus every alias spelling from command_ids.py and
ops/commands.py), then asks the real ShortcutManager to load them. For each spelling: did a chip
appear, and does it survive the next save? A spelling that loads to nothing is silently deleted from
the user's settings on the next save (F-D11).
"""
import json
import sys

import _app_harness as H


def scenario(mw, out):
    from setiastro.saspro import command_ids
    from setiastro.saspro.ops import commands
    from setiastro.saspro.shortcuts import SET_KEY_V1, SET_KEY_V2
    mgr = mw.shortcuts
    registered = sorted(mgr.registry)
    aliases = sorted((set(command_ids.COMMAND_ID_ALIASES) | set(commands.ALIASES)) - set(registered))
    spellings = registered + aliases
    out["registered"] = len(registered)

    def load(key, entries):
        for sid in list(mgr.widgets):
            try:
                mgr.widgets[sid].deleteLater()
            except Exception:  # noqa: BLE001
                pass
        mgr.widgets.clear()
        mgr.settings.remove(SET_KEY_V1)
        mgr.settings.remove(SET_KEY_V2)
        mgr.settings.setValue(key, json.dumps(entries))
        mgr.settings.sync()
        mgr.load_shortcuts()
        H.pump(seconds=0.3)
        loaded = {getattr(w, "command_id", None) for w in mgr.widgets.values()}
        mgr._allow_empty_save = True
        mgr.save_shortcuts()
        stored = json.loads(mgr.settings.value(SET_KEY_V2, "", type=str) or "[]")
        return loaded, {e.get("command_id") for e in stored}

    v2 = [{"id": f"t{i}", "command_id": cid, "label": cid, "x": 10 + (i % 20) * 40, "y": 10 + (i // 20) * 40}
          for i, cid in enumerate(spellings)]
    loaded, kept = load(SET_KEY_V2, v2)
    out["v2"] = {cid: ("kept" if cid in kept else "loaded-not-kept" if cid in loaded else
                       next((f"loaded-as {w.command_id}" for w in mgr.widgets.values()
                             if getattr(w, "label_source", None) == cid), "dropped"))
                 for cid in spellings}

    v1 = [{"id": cid, "x": 10, "y": 10} for cid in spellings]
    loaded1, kept1 = load(SET_KEY_V1, v1)
    out["v1"] = {cid: "kept" if cid in kept1 else "dropped" for cid in spellings}


H.run(scenario, sys.argv[1])
