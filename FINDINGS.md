# Findings

Each entry has an id (`F-###`), a date, the upstream sha it was seen on, evidence, impact, and the plan item it touches. States: **open** · **sent** (to Frank) · **fixed upstream** · **fixed by us** (PR) · **won't fix**. New entries go at the top. When a finding changes the plan, edit the item in `PLAN.md` too and link back here.

| Id | Date | Seen on | Finding | Plan item | State |
|---|---|---|---|---|---|
| F-017 | 2026-12-12 | 853f1484 | **Defaults parity is clean today** for the 7 dialogs it can read (CLAHE, Halo-B-Gon, Remove Green, WaveScale HDR, SatChroma, Morphology, Convo): every `get_preset()` key matches its ToolSpec and `ops/commands.py` default. FX and Cosmetic Correction have no spec to compare yet. dc580287 already fixed the drift this test would have found. | S0.3, S3 | info |
| F-016 | 2026-12-12 | 853f1484 | **Saved shortcuts: 139 of 262 command-id spellings are dropped on load and deleted from settings on the next save** (same for v1 and v2 formats). These are the alias spellings from `command_ids.py` and `ops/commands.py`; the 123 registered ids survive. `add_shortcut` looks the raw id up in the action registry with no normalization. The app saves registered ids itself, so this bites when an id is renamed or an older/other export is imported. Golden: `tests/stage/golden/persisted_shortcuts.json`. | S2.2 (F-D11) | open |
| F-015 | 2026-12-12 | 853f1484 | **Path matrix (default presets): 6 migrated tools are unknown to scripts**: `ctx.run_command` raises "Unknown command_id" for clahe, levels, pedestal, rgb_align, satchroma, texture_clarity. Every other tool gives identical pixels on drop, replay and script vs the CLI. Golden: `tests/stage/golden/path_matrix.json`. | S2.5 | open |
| F-014 | 2026-12-12 | 853f1484 | RGB Align is the only migrated tool whose shortcut drop (and replay) with an empty preset opens its dialog instead of running with defaults (`if preset:` in its drop branch). The path matrix records it as "no-edit". | S2.3 | info |
| F-013 | 2026-12-12 | 853f1484 | Stacking: `*_satmask.npy` sidecars were retired in 5662656f (2026-08-02); removed trails are baked in as 0.0 and recorded as **no-data (code 2)** in their own `nodata` layer, not in `count`. `build_rejection_layers` still counts code 2 as a rejection. The local satellite test was rewritten to the new rule. | S7 (report) | info |
| F-012 | 2026-12-12 | 853f1484 | The stacking tests' `SimpleNamespace` fakes broke three times in a month (AFN, geometry audit, drizzle weights/sigma) because Frank adds stacking helpers often. The fakes now fall back to the real `StackingSuiteDialog` methods with default settings, so new helpers don't break them. | S0.2, S7 | fixed by us |
| F-011 | 2026-12-12 | 853f1484 | One full run stalled 90 s in the defaults-parity test while deleting the CLAHE dialog with a preview job still in its `QThreadPool` (machine under load). Not reproduced in 3 reruns after the test started waiting for the pools. Possible teardown race in dialogs that own a `QThreadPool`; watch for it. | S0.3 | watch |
| F-010 | 2026-12-12 | db8bd177 | **Behaviour changes arrive in commits titled "translations".** db8bd177 ("latest translations") changed plate-solve output: `rotation_deg` is now the readable position angle (north up = 0) and the FITS-card value moved to `crota2_deg` (the solve golden went 0 → 180, parity normal → flipped). `sync.sh` must be read by files changed, never by commit title. | §1.2 step 1 | info |
| F-009 | 2026-12-12 | 1005077d | **Drizzle: the new default "exact rotated drop" square kernel does not reproduce the input on an identity transform with a point drop** (98/99 px differ, max 0.10 on a 9×11 synthetic stack); the axis-aligned kernel still does. Found by bisecting `test_drizzle_stack_one_group_matches_identity_input_for_point_drop` to 1005077d ("spec-chum optimizations", 2026-11-15), which made `stacking/drizzle_square_rotated` default True. Could be a half-pixel offset in the new kernel. Kept as a strict xfail. | S7 (report to Frank, R14) | open |
| F-008 | 2026-12-12 | 3cd130b1 | Frank's 14-day hot zones (`hotzones.sh`): `stacking_suite.py` 7.3k lines / 18 commits, then `halo_blaster_core`, `planetary_stacker`, `layers_dock`, `lunar_solver*`, `ser_stacker_dialog`, `gaia_database`, `sssc`, `wimi_sources`, `nbextract`, `sfcc`. `main_window.py`, `shortcuts.py` and `doc_manager.py` are **not** in his top 15 this fortnight, so the window for S2 is open now. | R10, S2 | info |
| F-007 | 2026-12-12 | 3cd130b1 | Translations are regenerated in bulk: one commit touched 12 `*_translations.py`, 13 `.ts` and 13 `.qm` files (about 9k lines per language in 14 days). Any PR that touches `translations/` will conflict. | R8 | info |
| F-006 | 2026-12-12 | faeb859a | The draft-1 overview page said the tests were "deleted" in dc580287. They were untracked with `git rm --cached` and are still on Frank's disk. The page also put the 172-module import cycle in the headline, but that cycle needs function-local imports. Module-level imports are acyclic. | overview page | fixed (page republished) |
| F-005 | 2026-12-12 | faeb859a | Pulling `dev` after dc580287 removed `tests/characterization` and `tests/tool_layer` from the main checkout (only `__pycache__` is left). The suites can be recovered from branch `tool-layer/4-tool-migrations` (e46601e3) and from `~/Code/saspro-test/tests`. | S0.1 | fixed by us (restored into `refactor-hq/tests`) |
| F-004 | 2026-12-12 | 3cd130b1 | `serviewer.py` no longer exists (removed in an earlier release), but `git log` still reports it in recent history. Don't list it in the code map. | S0.0 | info |
| F-003 | 2026-12-12 | 3cd130b1 | **Two filter classifiers.** f5539547 ("Fix SiO3 dual narrowband detection") fixed the stacking suite's own classifier. `nb_filter_names.classify_filter_name` still returns `DUAL_HA_OIII` for "SII/OIII Dual Band", "SiO3 Dual Narrowband" and "Antlia ALP-T SII/OIII". It is used by `nbextract`, `continuum_subtract`, `mosaic_master`, `quick_stack_worker`, `stacking_prerun` and `subwindow`. The same pattern (a fix lands in one copy only) is the main reason for "one calculation per tool". | S1.4 | open |
| F-002 | 2026-12-12 | 3cd130b1 | `setiastro.saspro.legacy.image_manager` imports with PyQt6 blocked (checked with an import hook). Frank's split (`image_manager_qt.py` plus a lazy `__getattr__` re-export) did this without moving files. `load_image` and `save_image` are now usable headless. | S6.2–S6.4 | fixed upstream |
| F-001 | 2026-12-12 | 3cd130b1 | Fixed upstream by Frank after the draft-1 review: the function-bundle drop (S1.1); the duplicate `_NAME_TO_COMMAND_ID` (now 1 definition, S1.2); the duplicate `changeEvent` (now 1); and `command_ids` now has `aberration_ai` → `aberrationai`. Still present: `from PyQt6 import sip` in `imageops/serloader.py` (S1.7). | S1.1, S1.2, D7 | fixed upstream |

## Carried over from draft 1 (verified on faeb859a; check again before acting)

These sit in plan items as "first PR of the batch" fixes. They are listed here so they can be sent to Frank as one list.

| Id | Finding | Plan item |
|---|---|---|
| F-D1 | ABE on a 96×128 frame at downsample 4 gives a max of 773.7 (ds 5: 3.6; other values: 0.925). At 192×256 every value is normal. | S1.3 |
| F-D2 | `load_image(..., return_metadata=True)` returns 4 values for a tables-only FITS and for RAW | S1.5 |
| F-D3 | Undo after commit-to-parent or after an SASv2 project load: an ndarray is pushed where a swap id is expected | S1.6 |
| F-D4 | Crop: the dialog uses Lanczos4, the preset uses bilinear | S3.2 |
| F-D5 | image_combine headless ignores the mask and the invert option | S3.4 |
| F-D6 | Rescale has two paths, and only the script path updates the WCS | S3.2 |
| F-D7 | GHS PIP strength 5.0 in the shortcut editor vs 1.0 in the dialog and headless | S3.1 |
| F-D8 | DarkStar `show_extracted_stars`: False in the `cc` spec vs True in the GUI and preset | S3.7 |
| F-D9 | Stacking settings read with conflicting defaults (`internal_dtype`, `refinement_passes`, `sigma_low`, `autocrop_enabled`) | S1.10 (report only) |
| F-D10 | Scripts: 16 aliases shown in help never resolve | S1.8 |
| F-D11 | `add_shortcut` returns None when the registry misses an id, and the next save drops the shortcut | S2.2 |
| F-D12 | Levels spec alias `histogram` conflicts with the histogram viewer id in `command_ids.py` | S2.1 |
| F-D13 | A test launch made real network calls (update and model checks) and binds a shared single-instance socket | S0.5 |
