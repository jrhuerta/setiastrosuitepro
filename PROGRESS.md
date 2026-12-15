# Progress log

Newest first. Each entry has a date, the upstream sha, and the plan item ids. Every Friday (or at a stage end) a **weekly report** goes at the top, using the template at the bottom of this file. It becomes the recap page sent to Frank.

---

## 2026-12-14 (S2.3b group 1: five tools on the one path) · upstream 7bf46893 · S2.3b

- Runner (`193e0970`): `ToolSpec.source` ("scale" today's default, "clip" = the dialogs' to_float01, "as_is" = Levels); `tool_registry.ONE_PATH`; `MainWindow._run_tool_on_doc` called by drop and replay before their branches; scripts use the tool layer for ONE_PATH tools; `run_core_on_document(info=)` for what a dialog's preview already computed; log line and replay record no longer need a front view or an MDI area; mask name in `tc.info`; `ToolSpec.mask_input` (core takes the mask, WaveScale HDR); `--save-mask` from `tc.info["mask"]` for any core.
- Tools, one commit each on `refactor/S2-dispatch`: Banding Blaster `193e0970`, Remove Green `b2133ac9`, Texture & Clarity `e12d337d`, WaveScale HDR `e8fcfc12`, White Balance `0efd6d6f`. Each drops its drop/replay branches; old helpers stay as thin wrappers until S2.3c.
- Pixels vs upstream (`tests/stage/_one_path_app.py`, npz compare): identical on every path, image kind and the ramp mask, except (a) WaveScale HDR integer images: every path used to come out almost white (integer check after float conversion), now = the float result; (b) Texture & Clarity script path (upstream could not run it; S2.5). Mask reading changes only for masks the app does not make (RGB, integer, other size, opacity < 1). Behaviour: Remove Green / White Balance on mono make no edit on any path and say why (Remove Green used to push a no-op undo step); Texture & Clarity drops without `c_rad` use the dialog's 3.0; WaveScale HDR drops/replay/scripts no longer build a hidden dialog with its own event loop; White Balance's dialog keeps `no_fallback` (an entry-point setting, not a second calculation).
- Tests (refactor-hq `7838dab9` … `a0bb508a`): new `tests/stage/test_one_path.py` (parity, one undo step, one replay entry, mask must matter; xfail upstream). Old-mask-reader tests expect the shared rule on the one path (`_legacy_mask_cases.expected_blend`). Ratchet: drop/replay/message-box/QSettings counts may fall. fast 374, tool_layer 355, stage 663 passed after each tool.
- Next: group 2 (Curves, Pedestal, Star Stretch, Levels: their drops gain the mask), then group 3 (CLAHE, Halo-B-Gon, Morphology, BN, WaveScale DE, …), then S2.3c.

## 2026-12-14 (S2.3 widened to one path per tool; S2.3a built) · upstream 7bf46893 · D15, S2.3a
- **Decision D15 (user):** one path per tool whatever starts it: same pixels, masks respected, replay recorded the same way. Dialog Apply is the reference (Frank's dc580287 rule). Built as S2.3a → S2.3b (runner, one commit per tool with a parity test) → S2.3c (delete helpers and branches). User: "I like your proposal on how to build it even if it's a larger S2".
- **Dialog survey (agent):** only 5 of 18 dialogs share Apply with the drop path; dialogs read the source 6 ways (integer clip in CLAHE, Halo-B-Gon, Levels, Morphology; ÷ data max in BN, WaveScale ×2, Pedestal); drops ignore the mask the dialog honours for Curves, Pedestal, Star Stretch, Levels; mask opacity is never below 1.0 anywhere (no control), so the opacity differences are moot. Explainer page corrected and republished (version 1797257288-2737).
- **Built and pushed:** `fcc071d5` S2.3a: `ops/apply_result.record_replay_command` is the one writer of the replay record (about 40 direct `_last_headless_command` writes converted, 26 files, −144 lines). Doubles removed: Levels, SatChroma, Unwarp, FX, Multiscale drops; WaveScale HDR opener hook and preset path. Convo's `cid` key fixed. Record timing unchanged, no pixel change.
- **Tests:** new fast `test_replay_record.py` (AST scan: no direct slot writes outside the window's method and the replay save/restore; 3 unit tests); path matrix counts replay-list entries per path (new `test_every_edit_records_replay_once`, xfail until S2.3b: 0 doubles left, 19 paths still record nothing — replay/script for most tools, drops of BN, Curves, Star Stretch, Texture & Clarity); test fakes now set the slot like the real method; SatChroma headless assertion accepts the S2.3a form; coupling ratchet `_PENDING_FALL` for `getattr_on_main_window` (431 → 420). Branch: fast 374 passed + 38 xpassed; tool_layer 355 passed; stage 663 passed, 2 xfailed (F-009, records). Upstream: tool_layer 355 passed, new rows xfail.
- **Next:** S2.3b, starting with the 5 tools whose dialog already shares the drop path.

## 2026-12-13 (S2 built so far; S2.3 and S2.7 paused for the user) · upstream 7bf46893 · S2.1, S2.2, S2.5, D14
- **Goal (user):** all of S2 on fork branch `refactor/S2-dispatch`, pushed; user reviews before any PR (D14). S2.1 choices: CLI words stay CLI-only; `histogram` = viewer in GUI, Levels on CLI.
- **Built and pushed:** `dda92515` S2.1 canonical_command_id (42 spellings newly resolve, none move; History label table moved to command_ids). `390dde8d` S2.2 canonical fallback in every action lookup, stored ids never rewritten (saved-shortcut losses 139 → 18; the 18 have no action at all, F-023). `157900f5` S2.5 scripts reach levels, pedestal, rgb_align, satchroma, clahe, texture_clarity.
- **Tests:** new fast `test_canonical_id.py`, `test_script_registry_tools.py`; pending rules (S2.1/S2.5) in `test_id_table.py`, (S2.2) `test_persisted_formats.py`, (S2.3/S2.5) `test_path_matrix.py`, (S2.5) `test_spec_matches_command_table.py`; `command_ids` added to QT_FREE. Branch: fast 373 passed + 24 xpassed; tool_layer 355 passed; persisted formats and path matrix pass. Upstream: green with the new rows xfailed.
- **S2.3 stopped:** inventory (Explore agent) showed only stat_stretch is on the shared path (F-024). Measured helper vs shared path (`scripts/s23_measure_paths.py`): identical with no mask on [0, 1]; differ with a mask (Halo-B-Gon, Banding Blaster edit the masked-out half), with 50% opacity (5 tools), and on a float image max 10 (9 tools clip). Replay records and logs differ for most tools. Side findings F-025 (Texture & Clarity `c_rad` 1.0 vs 3.0), F-026 (ABE ~4000 on a synthetic frame).
- **S2.7 stopped:** only 4 differences change what a script may pass (F-027).
- **Explainer page** for the user: `pages/S2-paths-explained.html`, https://claude.ai/artifact/1hSstJdY9i71aVQP5M1fPE. Waiting on the user's S2.3 and S2.7 choices. S2.4 and S2.6 not started.

## 2026-12-13 (S1 cleanup, S2 kickoff) · upstream 7bf46893 · S2
- **S1 cleanup:** non-strict pending markers removed from 10 test files (S1.3–S1.9, S1.11); serloader and ser_stacker moved from PENDING to QT_FREE; `_pending` rule dropped from `test_id_table.py`; id-table golden re-recorded (exactly the 16 S1.8 alias rows, logged in GOLDEN_LOG.md). Fast tier: 372 passed, 4 skipped, 1 xfailed (F-009). Stage tier: 661 passed, 8 skipped, 1 xfailed in 6 min 13 s.
- **S2 re-check on 7bf46893** (loop step 3):
  - 4 id tables: COMMAND_ID_ALIASES 183 (plan said 182), ops.ALIASES 83, CommandSpec aliases 39, ToolSpec 18 tools; 122 `reg()` ids.
  - id table: 189 / 258 spellings agree everywhere; **68 miss the normalizer** (16 script-only, 16 history-label-only, 25 ToolSpec-only CLI words like `stretch`/`wb`/`halo`, 11 in two tables); **1 clash**: `histogram` (ToolSpec → levels; reg() → histogram viewer; command_ids deliberately leaves it alone).
  - aberration_ai/aberrationai, cosmicclarity/cosmic_clarity, syqontools: already settled by the normalizer (no decision needed). Both `cosmicclarity` and `cosmic_clarity` are reg() ids; `histogram_transform` is a reg() id that normalizes to levels.
  - Coupling counts unchanged (81 drop branches, 51 replay, 63 message boxes). `add_shortcut` exact lookup still drops unknown ids (F-016). S2.5 still true: levels, pedestal, rgb_align, satchroma, clahe, texture_clarity have no script spec.
- **Kickoff page** `pages/S2-plan.html`, published privately: https://claude.ai/artifact/24QGnQnJfXkbA7ioFbgjff (slug 0892b640-9987-4980-9dec-37dc235d55a2). Two decisions asked: do the 25 ToolSpec-only words join the GUI table (default: no, CLI only); `histogram` (default: GUI → viewer, CLI keeps Levels).

## 2026-12-13 (sync before S2) · upstream 37cf90c0 → 7bf46893
- `scripts/sync.sh`: 13 new commits (our 10, the two merges, Frank's 7bf46893). fork/dev mirrors 7bf46893; `.last-sync` moved; `upstream-dev` test worktree at 7bf46893. No branch of ours conflicts.
- Hot zones, last 3 days: halo_blaster*, surface_mosaic, ai5_*, blink_comparator_pro, image_manager*, file_dialogs, doc_manager. **S2's files (`gui/main_window.py`, `shortcuts.py`, `command_ids.py`) unchanged since 3cd130b1** and not in the list.
- Note: `hotzones.sh N` takes **days**, not hours. The S1 "72 h" check ran over 72 days (stricter, so its conclusion stands).

## 2026-12-13 (S1 merged) · upstream 7bf46893 · S1.3–S1.9, S1.11
- Frank merged #164 (fed059ad, 12:18 UTC) and #165 (23723c1c, 12:19 UTC) as they were: no review comments, no changes to the commits.
- His next commit, 7bf46893 "docmanager" (AI5 licence/dust tools, stacking suite, surface mosaic, translations), touches only one of our files, `doc_manager.py`: +222, all additions (`_sync_size_metadata` keeps NAXIS/header size in step after edits, undo, redo and new views). It runs after our undo/redo success path; none of our lines change. All 10 commits still reverse-apply cleanly on origin/dev.
- Fast tier on 7bf46893: 350 passed, 4 skipped, 1 xfailed (F-009), 22 xpassed (all S1 + S1.11 rows).
- Still to do: drop the S1/S1.11 non-strict xfails, re-record the id-table golden, S2 kickoff page.

## 2026-12-12 (S1 PR opened) · upstream 37cf90c0 · S1.3–S1.9, D13
- Pre-check: `origin/dev` still 37cf90c0; fork branch = local (`792f9785`); `git merge-tree` against dev is clean. #164 open, no reviews yet.
- **User decision (D13):** open S1 now, alongside #164 — unrelated fixes, different files. One-off exception to R10/D10.
- **PR #165** https://github.com/setiastro/setiastrosuitepro/pull/165 — `jrhuerta:refactor/S1-known-bugs` → `dev`, body from `prs/S1-known-bugs.md`, 9 commits.
- After merge: drop the S1 non-strict xfails, re-record the id-table golden, then S2 kickoff page.

## 2026-12-12 (S1.11 found and fixed) · upstream 37cf90c0 · S1.11, F-022

- **Found while combining two mono O3 stacks** (305 + 144 frames, Normal blend, opacity 144/449): the merged image came out with 3 identical channels. Root cause F-022: `composite_stack` guarantees 3-channel output for the preview canvas, and the merge paths committed that array as document data.
- **User decision:** separate small branch + PR **after** the S1 PR (the S1 PR stays frozen). S1.11 gets its own row in PLAN.md; D12 (one PR for S1.3–S1.9) is unchanged.
- **Branch `refactor/S1.11-layers-mono-merge`** on the fork, one commit off 37cf90c0: `f86a2702` (+41 −2 in 2 files). New `collapse_mono_composite` in `layers.py`; both merge paths (`_merge_and_push`, `_merge_to_new_doc`) collapse the composite back to the base's mono format when the channels carry no colour; `_merge_and_push` also writes an honest `is_mono` again. `composite_stack` untouched (the live preview keeps its RGB array).
- **New fast test** `tests/fast/test_layers_mono_merge.py`: the S1.11 row is a non-strict xfail (upstream fails via the in-body import), plus a plain always-green guard that `composite_stack` stays 3-channel on both trees (an XPASS on upstream showed the first draft of that guard wrongly carried the xfail marker; fixed before committing).
- **Results:** upstream fast 350 passed, 23 xfailed (22 + S1.11); branch fast 350 passed, 22 xfailed, 1 xpassed in ~27 s; branch stage 639 passed, 8 skipped, 22 xfailed, 1 xpassed in 6 min 26 s (the 21 S1 rows xfail there because this branch is cut from dev, not from the S1 branch).
- No PR opened; draft at `prs/S1.11-layers-mono-merge.md`.
- **Author's design comment (2026-12-12):** the engine's 3-channel-everywhere rule is deliberate — mixed channel inputs (mono base, colour layer, mask) were the painful case, so it triplicates mono and treats everything the same; the fix is welcome if it plays nice with mixed inputs. It does, verified and now pinned in the test: masked mono layers over a mono base still collapse (mask doc may even be RGB — luma is taken before blending), and mono base + colour layer with a mask stays colour with the mask respected. **No code change needed** — the fix already keeps the engine triplicating and restores mono only at the commit boundary. PR draft gained a Design note + mask behaviour rows.
- **PR #164 opened upstream** (setiastro/setiastrosuitepro, base dev) at the user's request: "Layers: merging mono images keeps them mono". Description carries the design context (author's note + the masked/mixed-channel table) and states the tests are private and not part of the PR; the PR diff is exactly `layers.py` + `layers_dock.py` (+41 −2), no test files. **Queue flipped at the user's go-ahead:** #164 opens first; the S1-known-bugs PR now waits for it to close (one upstream PR at a time).

---

## 2026-12-12 (S1 built) · upstream 37cf90c0 · S1.3–S1.9, D12

- **D12:** all of S1 goes in one PR, one fix per commit (user). S1.10 stays report-only.
- **Branch `refactor/S1-known-bugs`** on the fork (old `refactor/S1.4-sii-dual-classifier` deleted): 9 commits, +71 −32 in 8 files. S1.4 7dfca82f · S1.7 e25cb297 · S1.3 76c7c582 · S1.8 34dc442e + 4ca906af · S1.9 65c42fe1 · S1.6 9f359476 + 0bcca21a · S1.5 792f9785. **No PR**: waiting for the user's yes. Draft description: `prs/S1-known-bugs.md`.
- **Decisions built at the page defaults** (the page was not answered): ABE clamps the downsample rather than refusing; S1.6 fixes the SASv2 load and the undo order, not the uncalled ROI commit path; S1.5 included because the user asked for all fixes (Frank's recent `image_manager.py` changes are far from the two edited returns).
- **S1.3 root cause:** a fit grid narrower than two sample patches merged the samples to ~7 points for a 6-term polynomial. Also hit 192×256 at ds 8. Clamp in `abe_run`, so dialog and headless both get it.
- **New fast tests** (all pending-fix xfails): `test_abe_small_frames`, `test_script_commands`, `test_project_shortcuts`, `test_undo_entries` (subprocess with its own TMPDIR, so no files land in a running app's swap), `test_load_image_returns`; `test_qt_free_imports` KNOWN_QT became PENDING; `test_id_table` accepts the S1.8 alias moves as pending.
- **Results on the branch:** fast 349 passed, 1 xfailed, 21 xpassed in 25 s; stage 638 passed, 8 skipped, 1 xfailed, 21 xpassed in 6 min 24 s. Upstream: fast 349 passed, 22 xfailed.
- **F-021:** a concurrent upstream run re-pointed the shared `src` link during the first stage run (0 XPASS gave it away). Fixed with a lock in `tests/conftest.py`; the stage run was repeated alone.
- `logs/` was committed by accident in S0; now untracked and ignored.

---

## 2026-12-12 (S1) · upstream 37cf90c0 · S1.3–S1.9

- **Sync:** 853f1484 → 37cf90c0 (PR #163 Halo Blaster, "macos fixes": blemish/halo blaster, `widgets/file_dialogs.py`). No watched file changed. Fast tier green on it.
- **Hot zones (72 h):** `legacy/image_manager.py` is hot, so S1.5 waits. The other S1 files are quiet.
- **Re-checked on 37cf90c0, all still present:** S1.3 ABE, S1.4 classifier, S1.5 (F-018), S1.6 (F-019), S1.7 `sip`, S1.8 (16 aliases), S1.9 (F-020, now confirmed rather than inferred).
- **S1.4 ready on the fork:** `refactor/S1.4-sii-dual-classifier` (7dfca82f, +7 −4 lines in `nb_filter_names.py`). Only the 6 SII dual-band names change; 32 other names are pinned unchanged by the new `tests/fast/test_filter_classifier.py`. **No PR**: waiting for the user's go-ahead.
- **S1 kickoff page:** `pages/S1-plan.src.html`, private artifact https://claude.ai/artifact/XJR9ie1wr7daRvb1zZ2XRD (4 decisions).
- **Test convention:** "fix pending upstream" markers are now non-strict xfails, so a fix branch stays green; `make` prints XPASS lines (`-rsX`) as the proof. Remove the marker after the merge. F-009 stays strict (report only).

---

## 2026-12-12 (S0 closed, S1 starts) · S0.5, D5

- **D5 changed:** test mode stays on the fork; it will not be sent to Frank. The S0.5 branch was cleaned up (the `test_mode` imports moved to the top of each file, not inside functions), squashed to 2310890d and force-pushed to the fork. Test-mode test and fast tier (315 passed) green on it.
- **S0 closed.** Moving to S1.

---

## 2026-12-12 (S0) · upstream 853f1484 · S0.1–S0.7

**Done**
- **S0.7** First real sync: upstream moved 3cd130b1 → 853f1484 (two translation commits; one also changed plate-solve output, F-010). `fork/dev` mirrored. A clean worktree `.worktrees/upstream-dev` (detached at `origin/dev`) is now the default test target.
- **S0.1** Suites restored into `tests/` (characterization, tool_layer, 3 loose, stacking, siril). The root `conftest.py` points them at `SASPRO_SRC` through a `src` symlink and fails if `setiastro` comes from anywhere else. The Siril tests are collected only when the target has the Siril modules (they are local, not upstream).
- **S0.2** Green on 853f1484. Goldens re-recorded with a reason per key (`tests/GOLDEN_LOG.md`). ABE goldens now use a 192×256 frame because of S1.3. Stacking fakes now fall back to the real methods (F-012). The satellite test was rewritten for baked-in zeros (F-013). The drizzle identity test was bisected to 1005077d (F-009).
- **S0.3** New fast tests: defaults parity (clean today, F-017), id-table golden, runtime-coupling ratchet, Qt-free imports with FITS load/save.
- **S0.4** New stage tests on a shared app harness (`tests/stage/_app_harness.py`): app smoke, path matrix (F-014, F-015), undo/redo + `.sas` round trip, saved shortcuts v1/v2 (F-016), I/O round trips.
- **S0.5** Branch `refactor/S0.5-test-mode` (3d5fde17, +28 lines, 4 files) pushed to the fork; **no PR** (D5: ask Frank first). `test_test_mode.py` passes on it. A control run on upstream stays stuck on the welcome window.
- **S0.6** `.github/workflows/tests.yml` runs fast + stage nightly against upstream dev, and on push or on demand for any repo/ref. The fork's default branch is now `refactor-hq`.
- `make fast`: **315 passed, 3 xfailed in 23.5 s**. `make stage`: **604 passed, 7 skipped, 3 xfailed in 6 min 21 s**.
- **CI green on GitHub** (run 49040636201): fast 315 passed in 41 s; stage 604 passed, 8 skipped, 3 xfailed in 7 min 11 s. The first run skipped 45 because the shallow checkout lacked 18f78bd1, which the colour-group dialog tests compare with. They now read history from `SASPRO_SRC`, and CI fetches that commit.
- **S0 exit criteria met.**

**To send Frank** (one message):
1. F-009 (report only, R14): drizzle "exact rotated drop" no longer reproduces the input on an identity transform with a point drop, since 1005077d.
2. F-016: 139 alias spellings of saved shortcuts are dropped on load and deleted on the next save (S2.2 will fix it on our side, if he agrees).
3. F-003 / S1.4: `nb_filter_names.classify_filter_name` still labels SII/OIII dual-band filters as Ha/OIII.

---

## 2026-12-12 (review) · upstream 3cd130b1 · D2, D4, D5, D10, D11

- **Plan approved** on the review page (https://claude.ai/artifact/QaVnwMS7L4Y2x82zreJYZK, now v2).
- Decisions: **D10** one PR open upstream at a time, so the tracks take turns; **D11** S2 (dispatcher) first after S0/S1; **D2** new Qt-free files go in a new `core/` subpackage, to be proposed to Frank with the S4 plan page; **D4** Frank approves each pixel-changing kernel PR; **D5** ask Frank for `SASPRO_TEST_MODE`.
- The reply marked D10 "kept as proposed" but picked **One** (the page's default was Two). Applied One.
- **Next:** S0.7 → S0.1 → S0.2.

---

## 2026-12-12 (later) · upstream 3cd130b1 · S0.0, D9

- **Decision D9:** the code map stays private. It is for us and guides the refactor, so no upstream PR. Moved to `CODEMAP.md` here. The main checkout loads it through `CLAUDE.local.md`, a symlink excluded in `.git/info/exclude`. The untracked `CLAUDE.md` there was removed. Rule R6 is now: a "What moved where" table in each PR, and `CODEMAP.md` updated here after each merge.
- The branch `refactor/S0.0-code-map` (b6c752de) is still on the fork and won't be sent.

---

## 2026-12-12 · upstream 3cd130b1 · S0.0, D1, D3, D8

**Agreement.** Frank agreed to incremental work toward a clean separation of UI, application surface, tools and algorithms. His conditions: nothing breaks; no huge PRs; the stacking suite, SFCC and WIMI come last; and he must still know where things are.

**Done this session**
- Pulled `dev` to 3cd130b1 ("platesolve nomenclature"). It contains Frank's fixes from the draft-1 review (F-001) and his in-place I/O split (F-002).
- Created this branch (`refactor-hq`, orphan) and moved the plan here as `PLAN.md`, now draft 2. Draft 2 adds the fork workflow (§1), tracking (§2) and visual-explainer checkpoints (§5); re-scopes S6 and S7; and replaces import enforcement with runtime-coupling ratchets (S8).
- Added `scripts/sync.sh`, `scripts/hotzones.sh` and `scripts/metrics.sh`, and copied `imports.py` and `scc.py` from the scratchpad.
- **S0.0 drafted:** `CLAUDE.md` code map plus a README pointer, in the main checkout (not committed). A script checked that every top-level module appears in the map and that every path in it exists.
- Recorded findings F-001 to F-008.
- Plan review page: `pages/plan-full.src.html` → https://claude.ai/artifact/QaVnwMS7L4Y2x82zreJYZK (private). Waiting for the review answers before S0 work starts.
- Corrected the overview page (F-006): tests "untracked" instead of "deleted"; the headline now names the coupling as run-time; I/O is Qt-free since 3cd130b1; three defects are marked fixed. Republished as version 1797106715-ea18. The page is **public**. Source copy: `pages/overview-architecture.src.html`.

**Baseline metrics** (`scripts/metrics.sh origin/dev`)

| metric | value |
|---|---|
| import graph | 451 modules, 582,759 lines, 82.0% in Qt modules; largest cycle (incl. function-local imports) 172 modules / 399,171 lines; module-level cycle size 1 |
| `if cid` branches in `_handle_command_drop_impl` | 81 |
| `if` branches in `replay_last_action_on_base` | 51 |
| tools with a ToolSpec | 20 |
| main-window finder functions | 25 |
| `topLevelWidgets()` calls | 32 |
| `getattr(<main window>, …)` calls | 431 |
| `QSettings(` sites | 532 |
| `except Exception` | 9,096 |

- Pushed `refactor-hq` and `refactor/S0.0-code-map` (b6c752de) to the fork; mirrored `fork/dev` to 3cd130b1. The PR to Frank waits on our review of the diff.

**Next:** S0.0 PR to Frank → S0.7 / S0.1 / S0.2 → S1.4, S1.7, S1.3.

---

## Weekly report template

```
## Week of YYYY-MM-DD · upstream <sha>
Merged:        <item — PR#>…
Open PRs:      <item — PR# — waiting on>…
Sent to Frank: <F-ids>
Upstream:      <n> commits; touched our watch list: <files>
Metrics:       <changed rows only, old → new>
Next three:    <item ids>
Recap page:    <artifact link>
```
