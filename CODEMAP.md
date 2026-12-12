# SAS Pro: code map for people and coding agents

This file says where things are and how a tool runs. It is **private to our fork** (branch `refactor-hq`), not part of upstream. Your main checkout loads it as `CLAUDE.local.md`, a symlink to this file. Keep it current: **every refactor PR updates this file**, on `refactor-hq`, when it lands. Frank sees what moved through the "What moved where" section of each PR description.

- **Package:** `src/setiastro/saspro/`. Paths below are relative to it unless they start with `src/` or `ops/` at the repository root.
- **Rules that every change must keep:** see README → *Contributing*. These are numpy 1.x, `opencv-python-headless`, float32 end to end, 0.0 = no data in stacking, `self.tr()` for user text, and the Qt lifetime rules.
- **Line numbers go stale quickly.** Find code by symbol name (`grep -n "def _handle_command_drop_impl"`), not by line number.

---

## 1. How a tool runs

The same tool can start from seven places. Only some of them share code.

| Start | Entry point | Then |
|---|---|---|
| Menu, toolbar, command palette | `QAction` built in `gui/mixins/toolbar_mixin.py` / `menu_mixin.py` → `MainWindow._open_<tool>_tool` | the tool's dialog (`<tool>.py`); Apply calls `doc.apply_edit(...)` |
| Shortcut chip dropped on a view | `shortcuts.py` → `MainWindow._handle_command_drop_impl(payload, target_sw)` (`gui/main_window.py`) | one `if cid == …` branch per tool, usually calling `<tool>_preset.py` or a tool-layer core |
| Replay last action | `MainWindow.replay_last_action_on_base` | its own `if` chain |
| Function bundle, view bundle | `function_bundle.py`, `view_bundle.py` | send each step back through the drop handler |
| Workflow | `workflows.py`, `workflow_graph.py` | opens each step's tool for the user |
| History Explorer | `history_explorer.py` turns history labels into command ids (`_NAME_TO_COMMAND_ID`) | the steps go to a bundle, then to the drop handler |
| Python scripts (Script Editor, `--run-script`) | `ops/scripts.py`, `ops/command_runner.py`, `script_bridge*.py` | `ops/commands.py` specs, or the tool layer |
| Command line `setiastrosuitepro process …` | `cli.py` → `process_cli.py` | tool layer only (`ops/tool_registry.py`) |

**Tool layer (for tools that have moved to it):** a tool has a `tool_specs/<tool>.py` (id, name, params, defaults) and a `tool_cores/<tool>.py` with `core(image, params, tc) -> ndarray`, which has no Qt. `ops/apply_result.py::run_core_on_document` runs the core, blends the mask, and calls `apply_edit`. Read `ops/TOOL_LAYER.md` and `tool_cores/MIGRATION.md`. The 20 specs today: abe, background_neutral, banding_blaster, cc, clahe, curves, halo_b_gon, levels, morphology, pedestal, remove_green, rgb_align, satchroma, solve, star_stretch, stat_stretch, texture_clarity, wavescale_dark_enhance, wavescale_hdr, white_balance.

**Adding a tool the old way still works:** a dialog module, `_open_<tool>_tool`, a `reg(...)` entry in `toolbar_mixin.py`, and an `if cid` branch. No new tool has to use the tool layer.

**Command ids:** `command_ids.py` maps every alias and old spelling to one id. Saved shortcuts, bundles and projects store ids as the user saved them, so never rewrite a stored id. Add an alias instead.

## 2. Documents, views and undo

| What | Where |
|---|---|
| `ImageDocument(QObject)`: image + metadata + masks; `apply_edit(new_image, metadata, step_name)` is the only way an edit should land | `doc_manager.py` |
| `DocManager(QObject)`: open documents, the active document, ROI preview documents (`_RoiViewDocument`), `_DocProxy` | `doc_manager.py` |
| Undo/redo: every undo state is written to a `.npy` swap file | `swap_manager.py` (`get_swap_manager()`) |
| An image window, and the views and widgets in it | `subwindow.py`, `mdi_widgets.py`, `mdi_canvas.py`, `imageops/viewport_*.py`, `imageops/tiled_canvas.py` |
| `.sas` project save/load | `project_io.py` |
| Headers and WCS after edits | `wcs_update.py`, `fitsmodifier.py`, `metadata_patcher.py`, `header_viewer.py`, `gui/mixins/header_mixin.py` |
| Masks | `masks_core.py` (data), `mask_creation.py` (dialog), `gui/mixins/mask_mixin.py` |
| Layers | `layers.py`, `layers_dock.py` |

## 3. The main window

`gui/main_window.py` holds `AstroSuiteProMainWindow`, built from 11 mixins in `gui/mixins/`:

| Mixin | Holds |
|---|---|
| `toolbar_mixin.py` | actions, toolbars, the `reg(...)` command table |
| `menu_mixin.py` | menus (`gui/menu_spec.py` lists them) |
| `file_mixin.py` | open, save, recent files |
| `geometry_mixin.py` | flip, rotate, rescale, canvas resize |
| `view_mixin.py`, `dock_mixin.py`, `dock_rail_mixin.py` | windows, docks, the dock rail |
| `header_mixin.py`, `mask_mixin.py` | header and mask actions |
| `theme_mixin.py`, `update_mixin.py` | themes and the update check |

`main_window.py` also holds `_open_<tool>_tool` for most tools, `_handle_command_drop_impl` and `replay_last_action_on_base`. Other `gui/` files are `command_palette.py`, `command_search.py`, `statistics_dialog.py`, `diagnostics_dialog.py` and `macos_help.py`.

## 4. Module map

One module per tool. Some tools also have a `<tool>_preset.py` (headless run for shortcuts) and a `<tool>_math.py` or `_engine.py` (the maths).

| Area | Modules |
|---|---|
| **Start-up and app shell** | `__main__`, `cli`, `gui_entry`, `single_instance`, `ssl_bootstrap`, `numba_bootstrap`, `numba_warmup`, `config`, `config_bootstrap`, `versioning`, `lazy_imports`, `fd_limit`, `fix_bom`, `pyi_rthook_astroquery`, `file_associations`, `subprocess_isolation`, `worker_env`, `settings_sandbox`, `memory_utils`, `thread_keeper`, `async_task`, `debug_utils`, `diagnostics`, `ai5_debug`, `ai5_debug_dialog`, `main_helpers`, `headless_utils` |
| **Welcome, setup, help** | `first_run_dialog`, `first_steps_tour`, `setup_center`, `setup_manager`, `start_panel`, `help_support`, `docs_explorer`, `cheat_sheet`, `docs/` (help HTML) |
| **GPU, models, downloads** | `runtime_torch`, `free_torch_memory`, `accel_installer`, `accel_workers`, `model_manager`, `model_workers`, `data_locations`, `cds_health` |
| **Workspace and windows** | `subwindow`, `mdi_canvas`, `mdi_widgets`, `dock_host_window`, `window_shelf`, `workspace_layout`, `view_drop`, `dnd_mime`, `image_compare`, `histogram`, `softproof_dialog_pro`, `save_options`, `status_log_dock`, `system_log_dock`, `log_bus` |
| **Commands and automation** | `command_ids`, `shortcut_registry`, `shortcuts`, `history_explorer`, `function_bundle`, `view_bundle`, `workflows`, `workflow_graph`, `process_console`, `console_lines`, `script_bridge`, `script_bridge_host`, `ops/commands`, `ops/command_runner`, `ops/scripts`, `ops/script_editor`, `ops/command_help_dialog`, `ops/settings`, `ops/benchmark` |
| **Tool layer** | `ops/tool_registry`, `ops/tool_context`, `ops/apply_result`, `ops/tool_command_adapter`, `ops/tool_cli`, `tool_specs/`, `tool_cores/`, `process_cli` |
| **Siril compatibility** | `ops/siril_compat`, `ops/siril_environment`, `ops/siril_sequences` |
| **Image I/O** | `legacy/image_manager` (`load_image`, `save_image`), `legacy/image_manager_qt` (`ImageManager`, `MaskManager`; also importable from `legacy.image_manager`), `legacy/xisf`, `xisf`, `file_utils`, `calibration_io`, `export_fits`, `batch_convert`, `batch_renamer`, `bayer_utils`, `color_space_manager`, `imageops/serloader`, `imageops/syq_io`, `imageops/webp_io`, `imageops/save_psb` |
| **Stretch and tone** | `stat_stretch`, `star_stretch`, `star_stretch_math`, `autostretch`, `ghs_dialog_pro`, `ghs_preset`, `histogram_transform_pro`, `histogram_transform_math`, `levels_preset`, `curve_editor_pro`, `curves_math`, `curves_preset`, `clahe`, `wavescale_hdr`, `wavescale_hdr_math`, `wavescale_hdr_preset`, `wavescalede`, `wavescalede_preset`, `wavescale_dse_math`, `texture_clarity`, `frequency_separation`, `fx_module`, `fx_preset`, `selective_color`, `selective_luma`, `satchroma_tool`, `satchroma_preset`, `imageops/stretch` |
| **Gradients and background** | `abe`, `abe_engine`, `abe_multiscale_gradient`, `abe_preset`, `gradient_abe`, `survey_gradient` (SRGC), `srgc_preset`, `graxpert`, `graxpert_preset`, `backgroundneutral`, `banding_blaster`, `pedestal`, `pedestal_math` |
| **Colour and narrowband** | `sfcc` (SPCC), `spectral_calibration_preset`, `sssc`, `sssc_loader`, `spectral_curves`, `whitebalance`, `imageops/starbasedwhitebalance*`, `remove_green`, `linear_fit`, `narrowband_normalization`, `imageops/narrowband_normalization`, `narrowbandintegration`, `nbextract`, `nb_filter_names`, `nbtorgb_stars`, `continuum_subtract`, `imageops/continuum_calibration`, `perfect_palette_picker`, `rgb_combination`, `rgb_extract`, `rgbalign`, `luminancerecombine`, `luminancerecombine_dialog`, `hdr_composition`, `hdr_composition_preset`, `pixelmath`, `image_combine` |
| **Stars, detail, repair** | `remove_stars`, `remove_stars_preset`, `starnet_cli`, `add_stars`, `star_spikes`, `astrospike`, `astrospike_python`, `halo_blaster`, `halo_blaster_core`, `halobgon`, `blemish_blaster`, `blemish_heal`, `clone_stamp`, `eraser_brush`, `cosmetic_correction`, `cosmetic_metal`, `morphology`, `convo`, `convo_preset`, `multiscale_decomp`, `debayer`, `imageops/diffuse_structure_mask` |
| **AI tools and engines** | `cosmicclarity`, `cosmicclarity_headless`, `cosmicclarity_preset`, `cosmicclarity_engines/`, `denoise_engines/`, `sharpen_engines/`, `starless_engines/`, `aberration_ai`, `aberration_ai_preset`, `rcastro`, `syqon_tools`, `syqon_studio`, `syqon_paths`, `syqon_model/`, `syqon_parallax_model/`, `syqon_prism_model/` |
| **Geometry** | `crop_dialog_pro`, `crop_preset`, `unwarp`, `derotate`, `gui/mixins/geometry_mixin` |
| **Output and presentation** | `signature_insert`, `ppp_collage`, `acv_exporter`, `astrobin_exporter`, `copyastro`, `flythrough`, `planetprojection`, `planetprojection_moon` |
| **Stacking** (see §5) | `stacking_suite`, `stacking_calibrated_scan`, `stacking_dark_level`, `stacking_gpu_mem`, `stacking_gpu_pipeline`, `stacking_intake`, `stacking_log_analysis`, `stacking_log_analysis_ui`, `stacking_master_picks`, `stacking_measure_worker`, `stacking_monitor`, `stacking_prerun`, `stacking_tune_dialog`, `stacking_worker_tune`, `star_alignment`, `star_alignment_preset`, `astroalign`, `ensemble_transform`, `normalized_recipe`, `sep_tiled`, `gpu_star_detect`, `gpu_warp`, `torch_calibration`, `torch_drizzle`, `torch_rejection`, `quick_stack`, `quick_stack_gpu`, `quick_stack_worker`, `live_stacking`, `live_stack_worker`, `comet_stacking`, `mosaic_master`, `mosaic_master_ui`, `seestar_mosaic`, `surface_mosaic`, `acquisition_summary` |
| **Deconvolution** | `mfdeconv`, `mfdeconvcudnn`, `mfdeconvsport`, `mfdeconv_prep`, `mfdeconv_earlystop` |
| **Planetary and SER** | `planetary_stacker`, `planetary_metadata`, `ser_stacker`, `ser_stacker_dialog`, `ser_stack_config`, `ser_batch_dialog`, `ser_calibration`, `ser_tracking` |
| **Blink and frame review** | `blink_comparator_pro`, `blink_fast_read`, `blink_measure_worker`, `blink_stream`, `dither_analysis`, `star_metrics`, `psf_utils`, `psf_viewer` |
| **Plate solving and Gaia** | `plate_solver`, `plate_solve_cli`, `plate_solution_check`, `gaia_blind_solver`, `gaia_database`, `gaia_downloader`, `gaia_quad_builder`, `gaia_quad_index`, `gaia_quad_tab`, `gaia_release`, `gaia_xp_codec`, `gaia_xp_photometry`, `quad_core`, `bright_stars`, `bright_stars_3d` (generated) |
| **Catalogues and sky** | `wimi` (What's In My Image), `wimi_loader`, `wimi_panels`, `wimi_search`, `wimi_sources`, `wimi_spectra_collage`, `wims` (What's In My Sky), `skychart_engine`, `skychart_ui`, `skychart_data_build`, `atlas_dialog`, `finder_chart`, `minorbodycatalog`, `orbit_explorer`, `equipment_profiles`, `altaz_field_rotation`, `lunar_elevation` |
| **Photometry and science** | `magnitude_tool`, `magnitude_regions`, `snr_tool`, `isophote`, `image_peeker_pro`, `aperture_flux_normalization`, `photometry_aavso`, `aavso_lightcurves`, `aavso_transform`, `exoplanet_detector`, `exoplanet_fit_dialog`, `exoplanet_frame_worker`, `exoplanet_photometry`, `exoplanet_sciplot`, `exoplanet_transit`, `supernovaasteroidhunter`, `slap_toolkit` |
| **Moon** | `lunar_solver`, `lunar_solver_dialog`, `lunar_relief`, `lunar_relief_viewer` |
| **Shared widgets** | `widgets/` (spin boxes, previews, image utilities such as `image_utils.blend_with_mask`, theme colours, file dialogs), `imageops/mdi_snap` |
| **Shared helpers** | `numba_utils`, `legacy/numba_utils`, `common_tr`, `i18n`, `generate_translations`, `resources`, `icon_packs`, `icon_table` |
| **Translations** | `translations/` (`.ts`, `.qm`, `*_translations.py`). These are regenerated in bulk, so don't edit them by hand in a feature PR. |

## 5. Large tools that work as programs of their own

`stacking_suite.py` (about 45k lines), `sfcc.py` and `wimi.py` each carry their own UI, settings and workers. Leave them alone unless the change is a fix inside them. Structural work on them comes last in the refactor, and only after asking.

## 6. Where code moved

Every move keeps the old import working with a re-export, so `from old.place import X` still works. New entries go at the top.

| Date | What | Old place (still importable) | New place |
|---|---|---|---|
| 2026-12-12 | `ImageManager`, `MaskManager` (Qt classes) | `legacy/image_manager.py` | `legacy/image_manager_qt.py` |

## 7. Notes for coding agents

- Make the smallest diff that does the job. Don't run a formatter, don't change line endings, and don't reorder imports in lines you didn't change.
- Don't rename modules or classes. Add a new file and re-export from the old one.
- Translation context is the class name. Moving a method with `self.tr()` strings to another class loses its translations.
- Saved shortcuts, bundles, workflows and `.sas` projects store command ids and preset keys. Read every old spelling, and write what was read.
- A preset default must equal the dialog's default. When the two differ, the dialog is right.
- Heavy imports (torch, astropy.wcs, astroquery) go inside the function that needs them.
