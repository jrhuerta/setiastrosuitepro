# Migrating a tool onto the tool layer

Pilot to copy: `tool_cores/stat_stretch.py` (core, `resolve_params`, `step_name`,
`log_line`, `describe`) plus how `stat_stretch.py` (the dialog) calls it.

A migrated tool is one module `tool_cores/<tool_id>.py` that registers a `ToolSpec`
with a `core(image, preset, tc) -> float32 ndarray`. Rules:

1. The core takes and returns arrays. No widget, no dialog, no `QMessageBox`, no
   document, no `QSettings`, no running `QApplication`. Settings arrive in `tc.settings`.
   Report problems with `tc.warn(...)` or `raise ToolFailed(...)`.
2. `core.resolve_params(preset)` returns the FULL parameter set: missing keys take the
   tool defaults and values land on the grid the dialog's controls use (spin-box
   decimals, integer sliders), so a shortcut gives the same pixels whichever way it runs.
3. The core does NOT blend the mask. `apply_result` does it, using the document's active
   mask (`honors_mask=True`). If the tool's old code blends differently (e.g. protect
   mode, invert, a mask it computes itself), keep that behaviour exactly; say so in your report.
4. `step_name(params, masked)` must return exactly the label the old code gave the undo
   step. `log_line(params, masked)` the console line the old apply wrote, if there was one.
5. The dialog keeps its widgets and calls the core (preview and apply) and
   `ops.apply_result.apply_result(...)` instead of its own blend + `doc.apply_edit`.
   Remove the dialog's private blend helper if nothing else uses it. Look, layout and
   shortcuts must not change.
6. In `process_cli.py` delete the tool's `_run_*` function and its `_register(Tool(...))`
   block; keep its `Param` list by moving it into the core module unchanged (same keys,
   types, defaults, min, max, choices, flags, notes, examples, aliases, `mask=` text).
   Output that goes through `ctx.masks` (for `--save-mask`) must still work: see how
   the wavescale tools append to it and keep that contract.
7. Tools that create extra documents (ABE's background model) return them through the
   context; see the old `_run_abe` and keep `extra_docs` behaviour identical.

## Done means

- `pytest tests/characterization tests/tool_layer` is green with NO edit to anything
  under `tests/characterization/golden/` and no weakened assertion. Run it from your worktree.
  Same pixels, same undo names, same masked results, same registry table.
- Your tool is picked up automatically by `tests/tool_layer/test_core_contract.py`.
- One commit per tool, message `Move <tool> onto the tool layer`.

## Result kinds: tools that are not image-in/image-out

`ToolSpec.kind` says what a tool produces:

| kind     | produces                                   | lives in            | example |
|----------|--------------------------------------------|---------------------|---------|
| `pixels` | a new image for a document (`core`/`run`)  | `TOOLS`             | everything above |
| `file`   | a file written by a file-in/file-out engine | `OTHER_TOOLS`      | `cc` (Cosmic Clarity) |
| `header` | a WCS header, plus files written around it | `OTHER_TOOLS`       | `solve` (plate solve) |

Only `pixels` tools go in `TOOLS`, so `process list`, `--save-mask` and the core
contract tests never see the others. They have no `core`/`run`; they are
described in `tool_specs/<tool>.py` (pure data, no Qt/numpy/engine import, so
`--help` stays cheap) and their command line is DERIVED by `ops/tool_cli.py`:

- `Param` carries the CLI shape (`short`, `dest`, `group`, `required`,
  `negatable` for `--x/--no-x`, `flag`) and `in_preset=False` for CLI-only options.
- `ToolSpec.cli` (a `CliSpec`) holds the per-tool rules: `preset_base` (keys present
  even when no option sets them), `preset_fixed` (constants layered on after the
  options), `preset_post`, `settings_derived`, and `engine` (for `file` tools,
  `engine(inp, out, preset, progress_cb)`, importing the heavy module lazily).
- `tool_cli.build_command_parser` (sub-commands, cc) / `build_parser` (one tool,
  solve) build argparse; `preset_from_args` builds the engine preset (a `Param.key`
  IS the preset key); `apply_settings` writes `Param.setting` options, then the
  `settings_derived` ones, into a settings store (solve).

A new file/header tool: write `tool_specs/<tool>.py`, `register(ToolSpec(kind=..., cli=CliSpec(...)))`,
and have the command line call `tool_cli`. Do not hand-write an argparse parser.
