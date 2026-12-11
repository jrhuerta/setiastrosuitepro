# src/setiastro/saspro/ops/tool_registry.py
"""
The one place a tool is described.

A `ToolSpec` says what a tool is called, what it takes (typed `Param`s) and how
to run it. The command line, the in-app shortcuts and drops, and scripts all
look tools up here instead of keeping their own tables.

A migrated tool has a `core`: a plain function `core(image, params, tc)` that
takes a float32 array and returns a float32 array. No Qt, no document, no
message boxes. Everything around it (reading the document, the active mask,
the undo step, the operation log) is done once, by `apply_result`. A tool that
has not moved yet keeps its old `run(doc, preset, ctx)`; callers cannot tell
the difference.

This module imports no Qt and no numpy-heavy code, so it is cheap to import.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


# ── typed options ───────────────────────────────────────────────────────────

@dataclass
class Param:
    """One tool option. `key` is the preset key the app's own shortcuts use."""
    key: str
    type: str                     # "float" | "int" | "bool" | "choice" | "str" | "json"
    default: Any                  # what the tool uses when the key is absent
    help: str
    choices: list[str] | None = None
    min: float | None = None
    max: float | None = None
    flag: str | None = None       # override the derived --kebab-case flag
    # Command-line shape, for tools whose parser is derived from the spec
    # (ops/tool_cli.py). All optional; a pixel tool never sets them.
    dest: str | None = None       # argparse dest when it differs from the one the flag implies
    short: str | None = None      # short spelling, e.g. "-i"
    group: str | None = None      # argument-group title in --help
    required: bool = False
    negatable: bool = False       # bool only: --x/--no-x (BooleanOptionalAction) instead of store_true
    in_preset: bool = True        # False: a CLI-only option (paths) that is not part of the preset
    setting: str | None = None    # header tools: the settings key this option is written to
    setting_value: Callable[[Any], Any] | None = None   # transform applied on the way to `setting`
    setting_when_set: bool = False    # write `setting` only when the option was given

    @property
    def option(self) -> str:
        return self.flag or "--" + self.key.replace("_", "-")


class ToolFailed(RuntimeError):
    """A tool could not run; the message is the reason shown to the user."""


# ── what a core may ask of the app ──────────────────────────────────────────

@dataclass
class ToolContext:
    """
    Everything a core is allowed to use besides its image and parameters.
    Nothing here is Qt. `settings` is a plain dict the caller fills in, so a
    core never reads QSettings itself.
    """
    log: Callable[[str], None] = lambda msg: None
    warn: Callable[[str], None] = lambda msg: None
    progress: Callable[[int, int], bool] = lambda done, total: True   # False = cancel
    settings: dict = field(default_factory=dict)
    info: dict = field(default_factory=dict)      # a core may leave notes for `describe`
    is_mono: bool = False


# ── command-line description (file / header tools) ─────────────────────────

@dataclass
class CliSpec:
    """
    How a tool that is not image-in/image-out is run from the command line.
    The parser, the preset and the settings are all derived from the spec's
    `params` plus these few rules; see ops/tool_cli.py.
    """
    command: str = ""             # sub-command word (cc) or "" for a tool with a parser of its own
    prog: str = ""
    description: str = ""
    epilog: str = ""
    preset_base: dict = field(default_factory=dict)    # preset keys present even when no option sets them
    preset_fixed: dict = field(default_factory=dict)   # constants layered on after the options
    preset_post: Callable[[dict], None] | None = None  # last-step fix-ups of the preset
    settings_derived: Callable[[dict], dict] | None = None   # settings computed from several options
    engine: Callable[..., Any] | None = None           # kind "file": engine(inp, out, preset, progress_cb)


# ── the spec ────────────────────────────────────────────────────────────────

@dataclass
class ToolSpec:
    id: str                                   # the app's command id
    name: str
    summary: str
    run: Callable[[Any, dict, Any], None] | None = None   # legacy: run(doc, preset, ctx)
    params: list[Param] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    notes: str = ""
    examples: list[str] = field(default_factory=list)
    mask: str = ""        # what --save-mask writes; empty: the tool has no mask
    # migrated tools
    core: Callable[[Any, dict, ToolContext], Any] | None = None
    step_name: Callable[[dict, bool], str] | None = None      # (params, masked) -> undo label
    describe: Callable[[dict, ToolContext, bool], None] | None = None   # console detail
    log_line: Callable[[dict, bool], str] | None = None       # one console line after an apply
    honors_mask: bool = True
    needs_stars: bool = False     # the core fails ("Too few stars") on an image without real stars
    # What the tool produces. "pixels": a new image for a document (core/run).
    # "file": a file-in/file-out engine. "header": a WCS header plus files.
    # Only "pixels" tools live in TOOLS; the others go to OTHER_TOOLS.
    kind: str = "pixels"
    cli: CliSpec | None = None
    # extra keys for the edit's metadata: (params, masked, result) -> dict
    extra_meta: Callable[[dict, bool, Any], dict] | None = None
    # extra edit metadata some tools always recorded: (params, masked, out, tc) -> dict.
    # A core may also set tc.info["undo_name"] to label the undo step differently from step_name.
    extra_metadata: Callable[[dict, bool, Any, Any], dict] | None = None

    def __post_init__(self):
        if self.core is not None and self.run is None:
            self.run = lambda doc, preset, ctx, _s=self: _run_core_on_document(_s, doc, preset, ctx)
        if self.run is None and self.kind == "pixels":
            raise ValueError(f"tool {self.id!r} has neither a core nor a run function")

    @property
    def migrated(self) -> bool:
        return self.core is not None

    def defaults(self) -> dict:
        return {p.key: p.default for p in self.params}


# Legacy name: process_cli and cli.py still say `Tool`.
Tool = ToolSpec

TOOLS: dict[str, ToolSpec] = {}
OTHER_TOOLS: dict[str, ToolSpec] = {}     # kind "file" / "header"; kept out of TOOLS on purpose
_ALIASES: dict[str, str] = {}


def register(spec: ToolSpec) -> ToolSpec:
    if spec.kind != "pixels":
        OTHER_TOOLS[spec.id] = spec
        return spec
    TOOLS[spec.id] = spec
    for a in [spec.id, *spec.aliases]:
        _ALIASES[a.lower().replace("-", "_")] = spec.id
    return spec


def resolve(name: str) -> ToolSpec | None:
    key = str(name or "").strip().lower().replace("-", "_")
    if key in _ALIASES:
        return TOOLS[_ALIASES[key]]
    # The app's own normaliser knows the long spellings ("statistical stretch").
    try:
        from setiastro.saspro.command_ids import normalize_command_id
        cid = normalize_command_id(name)
        if cid in TOOLS:
            return TOOLS[cid]
    except Exception:
        pass
    return None


def context_from_legacy(ctx, *, is_mono: bool = False) -> ToolContext:
    """A ToolContext over the CLI/app run context (anything with .log and .warn)."""
    return ToolContext(
        log=getattr(ctx, "log", None) or (lambda m: None),
        warn=getattr(ctx, "warn", None) or (lambda m: None),
        is_mono=is_mono,
    )


def _run_core_on_document(spec: ToolSpec, doc, preset: dict, ctx) -> None:
    from setiastro.saspro.ops.apply_result import run_core_on_document
    run_core_on_document(spec, doc, preset, context_from_legacy(ctx), main=getattr(ctx, "main", None))
