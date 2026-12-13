Title: Fix seven small bugs (one commit each)

## What
Seven user-visible bugs, one commit per fix, so each can be read, tested or reverted on its own. Nothing is moved or renamed.

| Commit | Fix | File |
|---|---|---|
| 7dfca82f | "SII/OIII Dual Band", "SiO3 Dual Narrowband" and other SII dual-band names were classified as Ha/OIII. A "dual" or vendor word now adds Ha/OIII only when the name doesn't already say SII or Hb. Same guard as the Stacking Suite's own copy got in f5539547. | `nb_filter_names.py` |
| e25cb297 | Unused `from PyQt6 import sip` removed: the SER loader and SER stacker import without Qt again. | `imageops/serloader.py` |
| 76c7c582 | ABE on a small image with a large downsample: the fit grid was about one sample patch wide, the samples merged to ~7 points for a 6-term polynomial, and the background overshot. The downsample is now capped so the grid stays two patches wide. Larger images are unchanged. | `abe_engine.py` |
| 34dc442e | Scripts: the aliases each command lists (and help shows), like `statstretch`, `scnr`, `bn`, now resolve instead of "Unknown command_id". | `ops/commands.py` |
| 4ca906af | Scripts: a TypeError raised inside a tool made `run_command` retry it with other argument shapes, running it on the document again. The call shape is now picked by binding the signature, and the tool runs once. | `ops/command_runner.py` |
| 65c42fe1 | `.sas` save now stores shortcuts like `save_shortcuts` does: keeps ones not shown yet, saves `_desired_pos` (not a clamped `pos()`), and takes out the canvas home-corner growth. | `project_io.py` |
| 9f359476 | Opening an SASv2 project put the undo images on the stack as arrays where swap ids are expected, so the first undo raised ValueError. They now go into swap like current projects. | `project_io.py` |
| 0bcca21a | Undo/redo deleted the swap state before checking it loaded, so a failed load lost the step. The state is now deleted only after it loads; otherwise the step goes back on the stack. | `doc_manager.py` |
| 792f9785 | `load_image(..., return_metadata=True)` returned 4 values for RAW files and table-only FITS. Supernova/Asteroid Hunter and Cosmic Clarity unpack 5 and failed on RAW. Both now return 5. | `legacy/image_manager.py` |

## What moved where
Nothing moved.

## Behaviour
| Fix | Before | After |
|---|---|---|
| Filter names | 6 SII dual-band names → `DUAL_HA_OIII` | `DUAL_SII_OIII` / `DUAL_SII_HB`; 32 other names checked, unchanged |
| ABE, synthetic gradient, output max | 96×128 ds 4: 0.629, ds 5–8: 0.363; 192×256 ds 8: 0.369 | 0.296 / 0.296 / 0.297 (ds 2 gives 0.269 / 0.278) |
| Script aliases | 16 listed aliases unresolved | 0 |
| Tool raising TypeError via script | ran 2× | runs 1× |
| `.sas` shortcuts | hidden dropped, clamped position, shift kept | as `save_shortcuts` |
| SASv2 project, first undo | ValueError | restores the image |
| `load_image` RAW / table FITS, `return_metadata=True` | 4 values | 5 values |

## Tests
fast tier: 349 passed, 4 skipped, 293 deselected, 1 xfailed, 21 xpassed in 25.28s   stage tier: 638 passed, 8 skipped, 1 xfailed, 21 xpassed in 6 min 24 s
goldens changed: none (the id table shows the 16 alias spellings now resolving to the command that lists them)

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01TAKU1tdrJQh1GSAzncNCrk
