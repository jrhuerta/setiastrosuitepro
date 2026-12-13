# Golden log

Every golden change, newest first: `file:key: old → new — cause <sha>`. A golden changes only when the cause is a named upstream commit or one of our behaviour-change PRs (PLAN.md R13). Re-record with `make golden`, then add the lines here in the same commit.

## 2026-12-13 · re-recorded against upstream 7bf46893 (S1 cleanup)

| Golden key | Change | Cause |
|---|---|---|
| `fast/golden/id_table.json`: 16 spellings (`background_extraction`, `background_neutralization`, `bn`, `graxpert_background`, `graxpert_denoise`, `green_neutralize`, `neutralize_background`, `remove_green_cast`, `save as fits`, `scnr`, `starstretch`, `statistical_stretch`, `statstretch`, `stretch_stars`, `survey_reference_gradient_correction`, `uhs`) | `command_spec` None → the CommandSpec that lists it as an alias; other columns unchanged | S1.8, 34dc442e (#165): `get_spec` honours `CommandSpec.aliases`. The temporary `_pending` rule in `test_id_table.py` is gone. |

## 2026-12-12 · first recordings against upstream 853f1484 (S0.3, S0.4)

| Golden | What it holds | Work list it gives |
|---|---|---|
| `fast/golden/id_table.json` | 258 command-id spellings → normalize / CommandSpec / ToolSpec / History label | S2.1 must keep or log every row |
| `fast/golden/coupling.json` | ceilings: 81 drop branches, 51 replay branches, 63 message boxes in the drop handler, 25 finders, 32 `topLevelWidgets()`, 431 `getattr(mw, …)`, 532 `QSettings(` | only fall (S8) |
| `stage/golden/path_matrix.json` | 18 migrated tools × drop / replay / script vs CLI | 6 script errors (F-015), rgb_align no-edit (F-014) |
| `stage/golden/persisted_shortcuts.json` | 262 spellings × Shortcuts v1 / v2: kept or dropped | 139 dropped (F-016) |

## 2026-12-12 · re-recorded against upstream 853f1484 (S0.2)

The suites were last recorded on the `tool-layer/4-tool-migrations` branch, before dc580287.

| Golden key | Change | Cause |
|---|---|---|
| `process_tools:stat_stretch:tuned`, `apply_contract:stat_stretch:tuned` | HDR knee 0.75 → 0.40 (target + 0.10); pixels and undo name change | dc580287: knee aligned to the dialog |
| `process_tools:levels:tuned` | grid values change (~2e-3) | dc580287: Levels K channel and unrounded mid, aligned to the dialog |
| `process_tools:levels:default`, `apply_contract:mask:levels` | one value 0.0295 → 0.02951 | dc580287: mid no longer rounded |
| `process_tools:curves:*`, `apply_contract:mask:curves` | max 0.92457 → 0.92458, 1e-5 grid changes | dc580287: Curves unified on `curves_math` |
| `process_tools:clahe:default`, `apply_contract:mask:clahe` | grid changes | dc580287: CLAHE tile default 128 px |
| `process_tools:abe:*`, `apply_contract:abe:*`, `apply_contract:mask:abe` | downsample 6 → 4; pixels re-recorded on a **192×256** frame | dc580287: ABE default ds 4. The 96×128 frame hits S1.3 (values up to 773), so ABE cases use `large_fits` (`characterization/conftest.py`) |
| `registry_contract:process_tools` | `abe.params[2].default` 6 → 4, `clahe.params[1].default` → 128 | dc580287 |
| `solve_cli:json_summary` | new key `crota2_deg: 0.0`; `rotation_deg` 0 → 180 and `parity` normal → flipped for the same synthetic solve | db8bd177 ("latest translations"): `rotation_deg` is now the position angle of image-up for people (N.I.N.A. convention); the FITS-card value moved to `crota2_deg`. See F-010. |
