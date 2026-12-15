# SAS Pro architecture plan: separate UI, application surface, tools and algorithms

**Status:** draft 2, approved on the review page 2026-12-12 (decisions D2, D4, D5, D10, D11), against upstream `dev` @ 3cd130b1. It replaces draft 1 (faeb859a) after two conversations with Frank (setiastro).

**Where this lives:** the orphan branch `refactor-hq` on our fork (`jrhuerta/setiastrosuitepro`), checked out at `.worktrees/refactor-hq`. That branch never merges into `dev`, so nothing here can leak into an upstream PR.

| File | Role |
|---|---|
| `PLAN.md` (this file) | What we will do, in what order, and how we test it. It is the only place that holds status (the ☐/◐/☑ marks). |
| `PROGRESS.md` | Dated log, newest first: what landed, upstream syncs, metric snapshots, weekly reports. |
| `FINDINGS.md` | Everything we learn on the way (bugs, traps, facts that change the plan), each with an id `F-###`. |
| `CODEMAP.md` | Private code map: where every module lives and how a tool runs. Loaded locally as `CLAUDE.local.md` (symlink). Not sent upstream (D9). |
| `pages/` | Visual-explainer sources (`*.src.html`) and the rendered pages, with their artifact links (§5). |
| `scripts/` | `sync.sh` (upstream sync and drift report), `hotzones.sh` (where Frank is working), `metrics.sh` (§9 numbers), `imports.py` and `scc.py` (import graph). |
| `tests/` | The private test suites (S0). They run against any SAS Pro checkout. |

Overview page ("why"): https://claude.ai/artifact/Hjjp2AB6L9XuGDuu6ZAWwd

---

## 0. Goal, agreement and end state

**Goal (agreed with Frank, 2026-12-12):** a clean separation between the UI, the application surface, the tools and the algorithms. We get there in small steps that merge one at a time. The large programs within the program (stacking suite, SFCC, WIMI) come last, after the rest has proven itself.

**Frank's conditions, in his words:**
- "just don't break anything";
- "no huge PRs, no massive overhauls";
- "i won't know where to find things anymore". This is his main worry. Every PR answers it with a "What moved where" table, and old import paths keep working (R5, R6). Our own map, `CODEMAP.md`, stays private (D9).

**End state.** Each layer may import only from the layers below it.

| Layer | Contents | May import |
|---|---|---|
| UI | dialogs, views, MainWindow (menus and docks only), stacking tabs | everything below |
| App surface | `AppContext` (documents, selection, log, history, jobs, settings), document store adapter, job runner, one command dispatcher | Tools, Core, Qt (no widgets) |
| Tools | `tool_specs`, `tool_cores`, `ops/tool_registry`, `ops/apply_result`, `ToolContext` | Core only, no Qt |
| Algorithms (Core) | document model, image I/O, kernels (stretch, masks, stars, WCS, sigma clip), engines | numpy, astropy, scipy, cv2, numba, torch |

**What Frank corrected in draft 1, and how this draft takes it in:**
- **Module-level imports have no cycle.** The "172-module cycle" exists only when imports inside functions are counted. The real coupling happens at run time: parent walks, `find_main_window` helpers, `getattr(mw, …)`, `topLevelWidgets()`. So progress is measured with runtime-coupling counts (§9), not with an import-linter contract.
- **The tests were untracked on purpose** (`git rm --cached`), not lost. Tests stay out of his repo, and live on `refactor-hq`.
- **He did the I/O step his way.** `ImageManager` and `MaskManager` moved to `legacy/image_manager_qt.py` with a lazy re-export, and `astropy.wcs` and `color_space_manager` are now imported lazily. As a result, `legacy.image_manager` imports without Qt (checked, F-002). Copy this pattern: split in place, re-export, measure.

---

## 1. Working alongside Frank: the fork workflow

Frank commits about 6 times a day, with fast batch merges, and works mostly in `stacking_suite.py` and the planetary, lunar and Gaia modules. **The refactor must never block him, never make him resolve a conflict, and never make him learn a new pattern before he wants to.**

### 1.1 Branches and remotes

| Ref | What | Rule |
|---|---|---|
| `origin` | `setiastro/setiastrosuitepro`, upstream | We never push here. Changes arrive only as PRs he merges. |
| `fork` | `jrhuerta/setiastrosuitepro`, ours | All our branches live here. |
| `fork/dev` | exact mirror of `origin/dev` | Moved only by `scripts/sync.sh`. We never commit to it. |
| `refactor-hq` | orphan branch: plan, progress, findings, tests, scripts, pages | Never merged anywhere. Make it the fork's default branch, so scheduled CI runs from it (S0.6). |
| `refactor/<item-id>-<slug>` | one branch per PR, cut from today's `origin/dev` | Lives 3 days at most. Pushed to `fork`, PR into `setiastro:dev`. |

### 1.2 The loop for every item

1. **Sync:** run `scripts/sync.sh`. It fast-forwards `fork/dev` and lists Frank's new commits. It shows which watched files changed (`scripts/watch.txt`) and which of our open branches now conflict. Paste the summary into `PROGRESS.md`.
2. **Check the hot zones:** run `scripts/hotzones.sh`. If a file this item touches has more than about 200 lines of his changes in the last 14 days, or any change in the last 72 hours, pick another item.
3. **Check the facts again on today's `origin/dev`.** The facts here are from 2026-12-12. On that day, two S1 bugs and an alias were already fixed upstream by the time we checked. If the item is already done, mark it ☑ "upstream", record a finding, and move on.
4. **Kickoff page:** for a structural item, draw the before and after (§5).
5. **Branch:** create `refactor/<id>-<slug>` from `origin/dev`. Write the smallest diff, then run the fast tier.
6. **PR:** use the template in §1.4. Run the stage tier if the PR ends a stage or touches dispatch, `apply_edit`, I/O or stacking. Push to `fork` and open the PR into `setiastro:dev`.
7. **While it is open:** run `sync.sh` daily. If it reports CONFLICT, we rebase that day. If he changed the same function, we close the PR and redo it on top of his version. **Conflicts are always ours to solve.**
8. **After the merge:** mark the item ☑ with the PR number, add a `PROGRESS.md` entry, and update `CODEMAP.md` if anything moved. At the end of a stage, run `metrics.sh` and make the recap page.

### 1.3 Rules (each comes from something that already happened)

| # | Rule | Because |
|---|---|---|
| R1 | **The dialog's Apply is the source of truth.** When a headless path differs, the headless path changes. | dc580287 fixed five defaults (Levels K, ABE ds 4, Curves 1.0, CLAHE 128 px, knee) in exactly this direction. |
| R2 | **The old way keeps working.** Frank can still add a tool as a dialog, `_open_x_tool` and an `if cid` branch. We never make the new layer mandatory. Moving his new code is our job, later. | Not blocking him is the deal. |
| R3 | **One seam per PR.** Under about 500 changed lines, and a move is never in the same PR as a behaviour change. | His median commit is 95 lines, and he merges easy PRs within hours. |
| R4 | **Behaviour changes get their own PR,** named as such, with before/after numbers. | He has to be able to judge it in one read. |
| R5 | **No renames.** New code goes in new files. Old import paths keep working through re-exports. | 0 renames in 6 months, and he finds code by memory. |
| R6 | **Every PR has a "What moved where" table** in its description. When it merges, `CODEMAP.md` on `refactor-hq` is updated: the module map, the "Where code moved" table, and "How a tool runs" if dispatch changed. | His main worry; and our map must stay true. |
| R7 | **Never canonicalize stored ids on write.** Normalize when reading. Every spelling ever saved must keep resolving. | Saved shortcuts, bundles and `.sas` files hold old ids. |
| R8 | **Byte-minimal diffs.** No formatter, no whitespace churn, LF endings. Never touch `translations/`. | He regenerates translations in bulk (40 files in 3cd130b1), so any PR that touches them conflicts. |
| R9 | **Keep translation contexts.** A method with `self.tr()` strings stays in a class of the same name. A moved class keeps its name. | The context is the class name, so moving the strings loses their translations. |
| R10 | **Stay out of hot zones.** Check `hotzones.sh` first. **Only one of our PRs is open upstream at a time** (D10). The next one goes up after it merges or closes. | Fewer conflicts on his side. |
| R11 | **No scaffolding in code.** No "added in a later PR" comments and no debug prints. Series notes go in the PR description. | He removed exactly these in dc580287. |
| R12 | **Tests never go upstream** unless he asks for them. | He untracks them on purpose. |
| R13 | **Re-recording a golden is a decision, not a fix.** Each changed key gets a one-line reason and the commit that caused it. | ABE (S1.3): a re-record can bake in a bug. |
| R14 | **Leave stacking, SFCC and WIMI alone** until S7, except for bug fixes inside them. | His condition. They are a program within the program. |
| R15 | **Open PRs when he merges:** mornings around 07:00–09:00 CST, or late afternoon. Not on release-bump days. | That is when he batch-merges. |

### 1.4 PR description template

```
## What
<one sentence; plan item S?.?>

## What moved where
| symbol | from | to | old import still works? |

## Behaviour
None (pure move) — or: before/after numbers

## Tests
fast tier: <summary line>   stage tier: <summary line or n/a>
goldens changed: none | key: old → new — cause <sha>

## Picture
<link to the before/after page, if any>
```

---

## 2. Tracking and reporting

- **Status** lives only in this file: the status board (§3) and the ☐ column of each item. Legend: ☐ not started · ◐ in progress (branch named) · ⧗ PR open (#) · ☑ merged (#, or "upstream" if Frank did it) · ✕ dropped (say why).
- **`PROGRESS.md`** gets an entry for every working session, PR merge or upstream sync that matters. Newest entries go first, and each has a date, the upstream sha and the item ids. Every Friday (or at a stage end) a **weekly report** goes at the top: what merged, what is open, findings sent to Frank, metric changes, and the next three items. That report is what we send Frank, as a recap page (§5).
- **`FINDINGS.md`** records every fact that matters later as `F-###`: what was seen, the evidence (sha, file::symbol, numbers), the impact, the item it touches, and its state. States: open · sent to Frank · fixed upstream · fixed by us (PR) · won't fix. A finding that changes the plan also edits the item it touches and links to it.
- **Metrics** (§9): run `scripts/metrics.sh` at each stage end and paste its table into `PROGRESS.md`. The §9 table keeps one column per stage end.

---

## 3. Status board

| Stage | Name | Depends on | Status | PRs merged / planned |
|---|---|---|---|---|
| S0 | Safety net: code map, private tests, test mode, fork CI | — | ☑ 2026-12-12 (all fork-only; nothing upstream, D5, D9) | 0 / 0 |
| S1 | Known bug fixes | S0.2 | ◐ all 7 fixed on fork branch refactor/S1-known-bugs (9 commits, +71 −32); **PR #165 open upstream** (D12; opened alongside #164 by D13); S1.11 (found 2026-12-12, layers mono merge) fixed and **PR #164 open upstream** | 2 / 2 |
| S2 | One id, one dispatcher | S0 | ◐ on fork branch `refactor/S2-dispatch`: S2.1, S2.2, S2.5, S2.3a built; S2.3 widened to one path per tool (D15) | 4 / 7 |
| S3 | Finish the tool layer (~45 tools) | S2.3 | ☐ | 0 / ~30 |
| S4 | Qt-free document model | S0 | ☐ | 0 / 7 |
| S5 | App surface: context, settings, jobs | S4.5 | ☐ | 0 / ~12 |
| S6 | Image I/O and shared kernels | S0 | ◐ (I/O done in place by Frank) | 0 / ~8 |
| S7 | Programs within the program: stacking, SFCC, WIMI (last, after asking) | S2–S6 proven | ☐ | 0 / ? |
| S8 | Keep it separated: runtime-coupling ratchets | S3, S5 | ☐ | 0 / 3 |

### Critical path

```
S0.0 (code map PR) ─┐
S0.1 → S0.2 → S0.3 ─┼─> S2.1 → S2.2 → S2.3 ──> S3.0 → S3.1 … S3.7 ──┐
                    │                                                ├─> S8 ──> S7 (ask first)
                    ├─> S4.1 → S4.2 → S4.3 → S4.5 → S5.1 → S5.3 … ───┤
                    └─> S6.5 … S6.12 (kernels) ──────────────────────┘
S0.5 (test mode) stays on the fork; the harness covers upstream runs.
S1 items are independent: send them early, they build trust.
```

After S0 there are three tracks: **A** dispatch and tools (S2, S3), **B** document and app surface (S4, S5), **C** kernels (S6). Only one PR is open upstream at a time (D10), so the tracks interleave rather than run in parallel. Track A goes first (D11). Work on the next item, such as its tests and its picture, can be prepared on the fork while a PR waits.

---

## 4. Test strategy

### 4.1 Where tests live

In `refactor-hq/tests/`. They run against any checkout given by `SASPRO_SRC` (the main checkout, a `refactor/*` branch worktree, or a clean `origin/dev` archive). The suites come back from `tool-layer/4-tool-migrations` (`tests/characterization`, `tests/tool_layer`, 3 loose tests), plus the local `tests/test_stacking_regression.py`, `stacking_synthetic.py` and `test_siril_*`.

**Trap:** the `saspro-test` venv has an editable install of `~/Code/saspro-test`. Without `PYTHONPATH=$SASPRO_SRC/src`, tests silently import the wrong tree. `conftest.py` must assert that `setiastro.__file__` is under `SASPRO_SRC`.

**Drift check:** fork CI runs the stage tier nightly against the newest `origin/dev`. A red night means Frank changed behaviour. The next session records it as a finding, either a bug to send him or an intended change that needs a golden re-record under R13.

### 4.2 Tiers

| Tier | When | Budget | Command |
|---|---|---|---|
| **fast** | every refactor step, before every commit | < 60 s | `make fast` |
| **stage** | before a PR that ends a stage or touches dispatch, `apply_edit`, I/O or stacking; nightly in CI | 5–10 min | `make stage` |
| **local-heavy** | before a release-sized merge; needs models or a GPU | open | `make heavy` |

**Fast tier**

| Test | Catches | Time (measured or estimated) |
|---|---|---|
| `test_cores_load_without_qt`, `test_lazy_tool_cores`, `test_io_loads_without_qt` (PyQt6 blocked in a subprocess) | runtime Qt leaks into cores and I/O; missing `TOOL_MODULES` entries | ~15 s (rgb_align ~10 s, mark it slow) |
| Core contract: input not written, float32 out, dtype matrix (u8/u16/u32, float with a hot pixel > 5, (H,W,1)), no copy of in-range float32 input | the dc580287 fixes to `source_float`, `legacy_source` and Halo-B-Gon (H,W,1) | ~10 s |
| Registry and table consistency, with `KNOWN_DIFFERENCES` as an allowlist that only shrinks | spec vs `ops/commands.py` drift | < 2 s |
| **Defaults parity:** spec default == `commands.py` PresetSpec == shortcut editor initial value == `main_window` fallback == dialog widget initial value (dialog built offscreen) | the dc580287 class of bug; the GHS PIP 5.0 vs 1.0, DarkStar and cosmetic gaps | 5–10 s |
| **Dialog-vs-headless parity,** one preset per migrated tool: dialog `seed_from_preset` + Apply vs `run_core_on_document` (atol 1e-5, same undo name, one undo step) | two calculations for one tool; mask handling; base doc vs view doc | ~15 s |
| Id table: every legacy spelling → the target it reaches today | dispatch changes that re-route an id | < 1 s |
| Coupling counts (`metrics.sh` subset): must not grow | new parent walks or `getattr(mw, …)` | < 2 s |
| Siril compat and stacking unit tests | stacking and Siril regressions | 5 s |

**Stage tier**

| Test | Catches | Time |
|---|---|---|
| Full characterization goldens (CLI, solve, cc, process tools, apply contract, registry contract) | any pixel or label change | 47 s |
| Full `tool_layer` suite, including dialog groups | dialog/headless divergence across presets and masks | ~184 s |
| App smoke: launch offscreen in test mode, open a FITS, close | start-up regressions, side effects at import time | 12–16 s |
| **Path matrix:** each migrated tool via drop on a view, drop on an ROI preview, replay last, function bundle, script `ctx.run_command`, CLI `process` → identical fingerprint | dispatcher differences | 2–3 min (est.) |
| Undo/redo depth, names and metadata restore; `.sas` save → load → undo | history refactor; ndarray vs swap-id entries | ~30 s (est.) |
| **Persisted formats:** load `Shortcuts/v1` and `v2`, `functionbundles/v1` with `cid` and `id` steps, workflow JSON, `.sass`, `.sas` with `_replay` → nothing dropped, every id resolves | id work in S2; silent shortcut loss | ~10 s (est.) |
| I/O round trips per format and depth, plus header, WCS, ROWORDER and BAYERPAT cases | I/O changes (his or ours) | ~30 s (est.) |
| Stacking regression on synthetic data | S7, and his stacking changes | 5 s |

**Golden policy:** record with `pytest --update-golden` in its own commit on `refactor-hq`, one line per changed key: `key: old → new — cause <sha>` (R13).

### 4.3 Definition of done for any PR

- [ ] fast tier green (summary line in the PR)
- [ ] stage tier green if required (§4.2)
- [ ] no golden changed, or each change listed with its cause
- [ ] coupling counts did not grow
- [ ] old import paths and ids still work
- [ ] "What moved where" section filled in (R6); `CODEMAP.md` updated on `refactor-hq` after the merge
- [ ] diff under ~500 lines, no churn, rebased on today's `origin/dev`
- [ ] the `PLAN.md` row and `PROGRESS.md` updated

---

## 5. Visual explainer checkpoints

Pages make each step easy to see, for us before we change code and for Frank before he reviews it. Sources go in `pages/`. Each page is published as a private artifact, and its link is recorded in `PROGRESS.md` and in the PR.

| When | Skill | Page | For |
|---|---|---|---|
| Before a stage starts | `/visual-explainer:generate-visual-plan` | `pages/S<n>-plan`: the items, the seams, what each PR touches and its order; open questions as `<ve-ask>` | us; send to Frank before the first PR of the stage |
| Before a structural PR (moves code or changes dispatch) | `/visual-explainer:visual-explainer` | `pages/<id>-before-after`: today's path vs the new one, with every arrow labelled; the files that move | Frank, linked from the PR |
| When a PR is ready | `/visual-explainer:diff-review` | `pages/<id>-diff` | self-review before pushing; Frank if the PR is large |
| At a stage end, or weekly | `/visual-explainer:project-recap` | `pages/recap-<date>`: what merged, metrics before and after, open findings, next items | Frank (the weekly report) |
| After a big upstream change, or monthly | `/visual-explainer:plan-review` | `pages/plan-review-<date>`: this plan against today's code; stale items marked | us |
| Before sending any page to Frank | `/visual-explainer:fact-check` | corrections in place | — |
| At a stage end | update the overview page (https://claude.ai/artifact/Hjjp2AB6L9XuGDuu6ZAWwd) with `metrics.sh` numbers | current state | everyone |
| Any time a mechanism is unclear (for example how `apply_edit` and swap undo interact) | `/visual-explainer:visual-explainer` or `/visual-explainer:state-machine` | `pages/explain-<topic>` | us |

---

## S0 · Safety net

Exit criteria: `CODEMAP.md` in place; fast tier < 60 s and green on `origin/dev`; stage tier green on `origin/dev`; fork CI running nightly.

| Id | Work | Where | Tests / proof | PR | ☐ |
|---|---|---|---|---|---|
| S0.0 | **Code map**, private: `CODEMAP.md` on `refactor-hq` (how a tool runs, documents and undo, main-window mixins, every module by area, "Where code moved", notes for agents), loaded locally through a `CLAUDE.local.md` symlink. The upstream branch `refactor/S0.0-code-map` (b6c752de) will not be sent (D9). | `refactor-hq/CODEMAP.md` | every top-level module listed once; every path exists (checked by a script) | — | ☑ private |
| S0.1 | Create `tests/`: restore the suites from `tool-layer/4-tool-migrations` (`git archive … tests`), the 3 loose tests and the local stacking/Siril tests. `conftest` reads `SASPRO_SRC` and asserts the import path. A `Makefile` with `fast`, `stage` and `heavy`. | `refactor-hq/tests` | suites import from the right tree | refactor-hq 0e8fae1d | ☑ 2026-12-12 |
| S0.2 | Bring the suites up to today's `origin/dev`. The 26 failures at faeb859a are intended dc580287 changes. Re-record the stat_stretch (knee), levels (K), clahe (128 px) and abe (ds 4) goldens, **using a frame of at least 192×256 for ABE** (S1.3). Turn the 6 Curves "differ by > 2e-4" tests into parity tests (the difference is now 0.0). The satchroma mono test patches `information`, not `critical`. Delete `test_core_without_apply_result_gives_a_clear_error`. Remove stat_stretch from `KNOWN_DIFFERENCES`. Add `_afn_models_for_group` and `_drizzle_gauss_sigma` to the stacking fake. Then check again against 3cd130b1. | `refactor-hq/tests` | all green except the S1 xfails | refactor-hq; tests/GOLDEN_LOG.md | ☑ 2026-12-12 (green on 853f1484; 3 strict xfails: S1.4 ×2, F-009) |
| S0.3 | New fast tests: defaults parity, one-preset dialog-vs-headless parity per migrated tool, id-table golden, coupling-count ratchet, `test_io_loads_without_qt` | `refactor-hq/tests` | fast tier < 60 s | refactor-hq tests/fast | ☑ 2026-12-12: defaults parity (7 dialogs), id table (258 spellings), coupling ratchet, Qt-free imports + FITS I/O. Dialog-vs-headless parity per tool stays in the stage tier (tool_layer dialog groups) |
| S0.4 | New stage tests: app smoke, path matrix for the migrated tools, undo/redo + `.sas` round trip, persisted-format fixtures | `refactor-hq/tests` | stage tier < 10 min | refactor-hq tests/stage | ☑ 2026-12-12: app smoke, path matrix (18 tools × 4 paths), undo + .sas round trip, saved shortcuts v1/v2, I/O round trips. Bundle and workflow JSON fixtures go into S2.2's first PR |
| S0.5 | **Fork-only:** `SASPRO_TEST_MODE=1`. It skips the welcome screen and SetupCenter, tip of the day, the update and model checks (a test launch made real network calls to github.com), and the exit confirmation (`ui/confirm_exit` blocks quit in `closeEvent`). It also uses a per-run single-instance socket (today it is `/tmp/SASpro-v3-<user>-shared` even with `SASPRO_NEW_INSTANCE=1`). Not sent upstream (D5). | `gui_entry.py`, `first_run_dialog.py`, update check, `main_window.closeEvent` | fork branch refactor/S0.5-test-mode (2310890d), no PR | ☑ fork-only 2026-12-12. `tests/stage/test_test_mode.py` passes on the branch and skips on upstream. Runs against upstream rely on the harness (--firstrun, SASPRO_INSTANCE, patched prompts). The branch is a reference, not rebased on every sync |
| S0.6 | Fork CI: GitHub Actions on `refactor-hq` (made the fork's default branch, so `schedule` runs). Ubuntu, Python 3.12, pinned and cached `requirements.txt`, apt `libegl1 libxkbcommon0 libgl1 libfontconfig1`, `QT_QPA_PLATFORM=offscreen`. Check out `origin/dev` and `refactor/*` as `SASPRO_SRC`. Runs nightly and on push. | `refactor-hq/.github/` | first nightly green | refactor-hq .github/workflows/tests.yml | ☑ 2026-12-12: green on GitHub (run 49040636201: fast 315 passed in 41 s; stage 604 passed, 8 skipped, 3 xfailed in 7 min 11 s). Fork default branch = refactor-hq; nightly 09:17 UTC |
| S0.7 | Write `scripts/watch.txt` (files that open items depend on) and run `sync.sh` once to set `.last-sync` | `refactor-hq` | sync report prints | refactor-hq scripts/watch.txt, .last-sync | ☑ 2026-12-12 (first sync 3cd130b1 → 853f1484) |

---

## S1 · Known bug fixes (one PR, one fix per commit: D12)

Each is a user-visible bug. These are what Frank values most, so send them first. All go in one PR, branch `refactor/S1-known-bugs`, one commit per fix (D12). Each changes behaviour, so the PR shows before/after numbers per commit and adds a regression test in `tests/`. **Check each again on today's `origin/dev` before starting (loop step 3).**

| Id | Bug | Evidence (symbols) | Fix | Test | PR | ☐ |
|---|---|---|---|---|---|---|
| S1.1 | Dropping a function-bundle chip with no inline steps failed silently (`cfg=` passed to `run_function_bundle_command`) | `shortcuts.py` bundle drop | — | — | upstream 3cd130b1 | ☑ upstream |
| S1.2 | `_NAME_TO_COMMAND_ID` was defined twice, and the second copy dropped 12 labels | `history_explorer.py` | — | table test still worth adding; check the fuzzy `bn` match | upstream 3cd130b1 | ☑ upstream |
| S1.2b | Duplicate `changeEvent` on the main window | `main_window.py` | — | — | upstream | ☑ upstream |
| S1.3 | ABE gives values up to 773 on small images at downsample 4 (no guard when the grid is too small for the patch) | 96×128 frame: ds 4 → max 773.7, ds 5 → 3.6, ds 2/3/6/8 → 0.925; 192×256 all normal | clamp downsample and patch to the image size, or fail with `ToolFailed` | refactor/S1-known-bugs 76c7c582 | ☑ merged in #165 (23723c1c) |
| S1.4 | Filter classifier: "SII/OIII Dual Band" and "SiO3 Dual Narrowband" → `DUAL_HA_OIII`. **Still wrong on 3cd130b1.** f5539547 fixed only the stacking suite's own copy, and `nb_filter_names.classify_filter_name` (used by `nbextract`, `continuum_subtract`, `mosaic_master`, `quick_stack_worker`, `stacking_prerun`, `subwindow`) was not fixed. See F-003. | `nb_filter_names.classify_filter_name` | check the SII markers before the generic dual rule; then point the stacking copy at the shared function in a separate PR | the 2 xfails in `test_stacking_regression.py` pass; `tests/fast/test_filter_classifier.py` (38 names, 6 S1.4 rows) | refactor/S1-known-bugs 7dfca82f | ☑ merged in #165 (23723c1c) |
| S1.5 | `load_image(..., return_metadata=True)` returns 4 values for a FITS with no image HDU and for RAW | `legacy/image_manager.load_image` | return 5 values; first check the callers that unpack 4 | refactor/S1-known-bugs 792f9785 | ☑ merged in #165 (23723c1c) |
| S1.6 | Undo raises after "commit to parent" or after loading an SASv2 project. An ndarray is pushed where a swap id is expected, and undo deletes the swap state before checking that it loaded. | `doc_manager.commit_to_parent` area, `project_io` legacy load, `ImageDocument.undo` | accept both kinds of entry; delete only after a successful load | refactor/S1-known-bugs 9f359476 + 0bcca21a | ☑ merged in #165 (23723c1c) |
| S1.7 | An unused `from PyQt6 import sip` keeps the SER stacker bound to Qt (still there on 3cd130b1) | `imageops/serloader.py` | delete the line | refactor/S1-known-bugs e25cb297 | ☑ merged in #165 (23723c1c) |
| S1.8 | Scripts: 16 aliases shown in help never resolve (`get_spec` ignores `CommandSpec.aliases`). The TypeError retry chain can run a tool twice. | `ops/commands.get_spec`, `ops/command_runner` | honour the aliases; call with one known signature | refactor/S1-known-bugs 34dc442e + 4ca906af | ☑ merged in #165 (23723c1c) |
| S1.9 | `.sas` save skips hidden shortcut widgets and saves `pos()`, not `_desired_pos` (inferred, check first) | `project_io` vs `shortcuts.save_shortcuts` | use the same rule as `save_shortcuts` | refactor/S1-known-bugs 65c42fe1 | ☑ merged in #165 (23723c1c) |
| S1.10 | Stacking settings are read with conflicting defaults (`stacking/internal_dtype` float64 vs float32, `refinement_passes` 3 vs 1, `sigma_low` 3.0 vs 2.0, `autocrop_enabled` True vs False). **This one is inside the stacking suite: report it to Frank only (R14).** | `stacking_suite.py` | Frank decides (D6) | — | — | ☐ report |
| S1.11 | Found while merging two mono O3 stacks (305 + 144 frames) with layers: `composite_stack` always returns 3 channels ("Ensures 3-channel output", for the preview canvas), and the merge paths pushed that array into the document as-is, so mono + mono → RGB with 3 identical channels; `_merge_and_push` also kept the base's `is_mono` metadata. `_push_merged_as_new_doc`'s `is_mono` test could never fire. See F-022. | `layers.py` / `layers_dock.py` | collapse the composite back to the base's mono format at the two commit paths when the channels carry no colour (the rule PixelMath's `eval_single` already applies) | refactor/S1.11-layers-mono-merge f86a2702 | ☑ merged in #164 (fed059ad, 2026-12-13) (user, 2026-12-12; opened first, before the S1 PR — S1's waits for it to close; tests not included, per convention) |

Tool-specific mismatches (crop interpolation, the image_combine mask, the two rescale paths, GHS, convo, srgc, cosmetic) are fixed inside their S3 batch, as the first PR of that batch.

---

## S2 · One id, one dispatcher

Why: today 9 tables name tools and 4 dispatchers run them, and none of the GUI ones uses the registry. Collapsing them is what makes S3 cheap (a new tool = spec + core, nothing else).

Exit criteria: one `canonical_command_id()`; every drop/replay/bundle of a migrated tool goes through `run_core_on_document`; the 18 migrated tools have no branch left in `_handle_command_drop_impl` or `replay_last_action_on_base`; path-matrix test green.

| Id | Work | Tests | Risk / note | PR | ☐ |
|---|---|---|---|---|---|
| S2.1 | One `canonical_command_id()` in `command_ids.py`, built from the union of: 182 `COMMAND_ID_ALIASES`, 83 `ops/commands.ALIASES`, `tool_specs` aliases, all 122 `reg()` ids, History Explorer labels, special ids (`script:`, `function_bundle`, `bundle_functions`, `bundle`, `__bundle_exec__`). Resolve conflicts explicitly: drop `histogram` from Levels aliases (it is the histogram viewer, `command_ids.py:66`); pick one Aberration AI id (`aberrationai` vs `aberration_ai`), keep the other as alias; same for `syqontools` vs `syqon_prism`/`syqon_starless`, `cosmicclarity` vs `cosmic_clarity`. Old functions become thin wrappers. | id-table golden; conflict test (no alias maps differently in two tables) | low; pure lookup | | ☐ |
| S2.2 | Normalize on read everywhere: `add_shortcut` and add-from-payload (today a miss silently deletes the shortcut on next save), keybind apply, toolbar Hidden/Assignments, workflow opener, `_find_action_by_cid`, replay (`main_window.py:6747`), `_NOOP_CIDS`, preset opener/editor, bundle steps keyed `cid`/`id`. Never rewrite stored ids. Keep every `reg()` key registered. | persisted-format fixtures: nothing dropped | medium: touches `shortcuts.py` | | ☐ |
| S2.3 | **One path per tool (D15).** **S2.3a** one replay record: `ops/apply_result.record_replay_command` is the only writer of `_last_headless_command` (besides the window's own method and the replay save/restore swap); doubles removed (Levels, SatChroma, Unwarp, FX, Multiscale drops; WaveScale HDR opener hook and preset). **S2.3b** the runner: dialog Apply, drop, replay, script and CLI all call `run_core_on_document`; one mask rule (active mask, ints ÷ type max, RGB → grey, resize, clip, opacity); one source rule declared on the ToolSpec (default ints ÷ type max, floats clipped; exceptions declared, e.g. ABE raw). One commit per tool: first the 5 whose dialog already shares the drop path (Banding Blaster, Remove Green, Texture & Clarity, WaveScale HDR, White Balance), then the 4 whose drops ignore the mask (Curves, Pedestal, Star Stretch, Levels), then the integer-scaling fixes (CLAHE, Halo-B-Gon, Levels, Morphology; BN, WaveScale ×2, Pedestal). **S2.3c** delete the per-tool helpers and those tools' branches in `_handle_command_drop_impl` and `replay_last_action_on_base`. | parity test per tool: same image (uint8, uint16, float, float > 1, H×W×1) and mask through every entry point gives identical pixels, one undo step, one replay entry; path matrix records = 1 per edit | medium: `main_window.py` hot zone; pixel changes listed per commit for Frank (D4) | | ◐ S2.3a built; S2.3b group 1 built (5 tools) |
| S2.4 | Headless contract: in drop/replay branches, `QMessageBox` → `_drop_failed` (63 + 33 call sites, do it per tool as branches move); enter `_headless_command_run` for Function Bundle dialog, HCD bundle branches, scripts. A failed step stops or reports, never shows a modal mid-bundle. | bundle with a failing step finishes with a report, no modal | medium | | ☐ |
| S2.5 | Scripts reach every registry tool: `get_spec` falls back to `TOOLS` (levels, clahe, satchroma, texture_clarity, pedestal, rgb_align raise "Unknown command_id" today) | script test per migrated tool | low | | ☐ |
| S2.6 | Generate the preset-opener map, replay map, `_NOOP_CIDS`, History labels and palette entries from `ToolSpec` fields | tables equal today's (golden) | low | | ☐ |
| S2.7 | Shrink `ops/commands.py` to tools not yet migrated; `command_spec_for` builds specs from `TOOLS` for migrated ones | registry contract | low | | ☐ |

---

## S3 · Finish the tool layer

Why: S2 removes dispatch for migrated tools only; ~45 tools still live in dialog methods and 82 branches.

### S3.0 Layer shapes first (one PR each, before the batch that needs it)

| Id | Shape | Needed by | ☐ |
|---|---|---|---|
| S3.0a | `ToolContext.status(str)` and `ToolContext.cancelled()` (replaces the `rgbalign.py:728` workaround) | long-running batches | ☐ |
| S3.0b | Geometry result: core returns new shape + `M_src_to_dst`; `apply_result` runs `update_wcs_after_crop` / WCS transform | S3.2 | ☐ |
| S3.0c | Named secondary inputs (`secondary_images` / `inputs={"ref": doc}`) | S3.4 | ☐ |
| S3.0d | Multi-output: generalize ABE's `extra_docs` | S3.5 | ☐ |
| S3.0e | External-process / engine tools: temp files, GPU setting via `tc.settings`, progress | S3.7 | ☐ |
| S3.0f | Move cores' upward helpers down: `console_lines._describe_*` → spec `describe`; `process_cli._check_points`/`_need_colour` → `ops/tool_checks.py`; `widgets.image_utils` kernels → core (S6.4); PyQt6 inside abe, rgb_align, wavescale_dark_enhance cores → callbacks | import contract | ☐ |

### Per-tool checklist (copy into each migration PR)

1. Find every default for the tool's params: spec, `ops/commands.py`, `shortcuts.py` preset editor, `main_window.py` fallbacks, dialog widgets, QSettings last-used. **Make them equal to the dialog in a separate first PR.**
2. Find every calculation path: preview, Apply, replay branch, drop branch, preset function, headless function, CLI. List private helpers (`_source_float`, `_blend_*`, LUT builders).
3. Write the core; dialog preview and Apply call it; delete the helpers from step 2.
4. Mask: default `honors_mask=True` and let `apply_result` blend; if the tool keeps its own blend, say why in the spec.
5. Source scaling: `source_float`, or `scale_float_source=False`, or `legacy_source` — match what the dialog does today.
6. Core never writes into its input; returns a new array.
7. Add to `TOOL_MODULES`, the S2.3 allowlist, and the parity/path-matrix tests; delete the tool's HCD and replay branches.
8. Dtype matrix and (H,W,1) case pass.

### Batches (ordered by value ÷ risk; from the inventory)

| Id | Batch | Tools | First PR (parity fixes found today) | Size | ☐ |
|---|---|---|---|---|---|
| S3.1 | Pure array, one image | ghs, fx, rgb_to_mono, mono_to_rgb, swap_rb, extract_luminance (in place), geom_invert | GHS PIP strength 5.0 in editor vs 1.0 dialog/headless (`shortcuts.py:6964`); GHS schema gap and no grid quantization (`ghs_preset.py:71-127`); rgb_to_mono default depends on toolbar state `luma_method` (`main_window.py:5900`); check source scaling (they use `np.asarray(float32)` not `source_float`) | 4–5 PRs | ☐ |
| S3.2 | Geometry (size + WCS) | flips, rot cw/ccw/180, rotate_any, rescale, resize_canvas, crop, unwarp | rescale has two paths: drop → no WCS update (`geometry_mixin.py:1692`), script → WCS update (`:1662`); editor has no `method`; crop dialog Lanczos4 (`crop_dialog_pro.py:2901`) vs preset bilinear (`crop_preset.py:136`) | 4–5 PRs | ☐ |
| S3.3 | One image, dialog-heavy | cosmetic_correction, multiscale_decomp (single output), convo, debayer, selective_color, selective_lum | convo headless builds a dialog (`convo_preset.py:460`) and ignores the mask; RL iterations 100 vs 200; cosmetic seeds from QSettings and lacks `protect_sigma`/`star_ratio` in the editor; debayer editor lacks `method` | 5–6 PRs | ☐ |
| S3.4 | Two or more images | linear_fit, recombine_luminance, image_combine, pixel_math, rgb_combine, hdr_composition | image_combine headless ignores mask/invert (`main_window.py:5378`); recombine preview vs apply use different functions | 4–5 PRs | ☐ |
| S3.5 | Multi-output | rgb_extract, nbextract, multiscale split, extract_luminance (new view), narrowband_normalization, remove_stars stars image | — | 3–4 PRs | ☐ |
| S3.6 | Network / long-running | srgc, sssc, plate_solve drop (sfcc moves to S7; star_align/star_register wait for S7, as they belong to the stacking family) | srgc headless ignores `ms*`, `source`, `stretch_mode` (`survey_gradient.py`, the srgc headless function) | 3–4 PRs | ☐ |
| S3.7 | External process / AI | graxpert, rcastro, remove_stars, cosmic_clarity (reconcile `cc` spec and two headless paths), aberrationai, syqontools | DarkStar `show_extracted_stars` False in `cc` spec vs True in GUI/preset; `chunk_size` fixed 512 vs dialog default | 4–6 PRs | ☐ |
| S3.8 | Leave interactive / out of scope | signature_insert, star_spikes, create_mask, blemish_blaster, clone stamp, ppp, export_fits | keep as UI-only tools; registry entry `ui_only=True` so dispatch opens the dialog | 1 PR | ☐ |

Line numbers in S2–S7 are from faeb859a. Find the code by symbol before starting (loop step 3).

Exit criteria for S3: `_handle_command_drop_impl` has only `open_tool`, `script:`, bundle and UI-only branches; `replay_last_action_on_base` is a registry call; `ops/commands.py` and `process_cli.TOOLS` are generated from the registry.

---

## S4 · Qt-free document model

Why: `ImageDocument(QObject)` and `DocManager` reading the active document from the MDI area are why no edit runs without a QApplication. This blocks headless tests, the CLI without Qt, and S5.

Facts that constrain the design (verified):
- `process_console.py:236` patches `apply_edit` only if it is in each class's own `__dict__`; moving it to a base class silently stops edit counting. Keep a delegating `apply_edit` on `ImageDocument`.
- `function_bundle.py:846-870` probes `edit_count/revision/version/history/_history`; do not add those attribute names.
- `project_io` reads/writes `doc._undo/_redo` directly (`:635`, `:978-1032`, `:1339`); keep them as properties.
- `.sas` projects store no pickled class paths, so moving classes does not break projects.
- SwapManager is created at import (reads QSettings, cleans orphans, starts a thread); snapshots alias live arrays; undo metadata copies are shallow.
- `DocManager` is rebuilt 6 times after startup (`main_window.py:2474`, `:3693`, …): anything holding it must look it up each time.
- `_apply_edit` metadata merge protects 5 keys; `wcs`, `header`, `xisf_meta`, `FITSKeywords` are overwritten even by `None`.

| Id | Work | Tests | PR | ☐ |
|---|---|---|---|---|
| S4.1 | Characterization only (saspro-tests): `apply_edit` → one undo step, name, `_replay`, float32 contiguous, protected keys survive `None`, `wcs`/`header` do not (pin today), redo cleared + swap files deleted, `changed` once, `dirty`; undo/redo pixels + metadata + sticky WCS; ROI doc `_pundo`; `.sas` round trip; `close()` twice no deadlock; process-console edit count | new suite green on `dev` | — | ☐ |
| S4.2 | `HistoryStore` protocol, SwapManager default; lazy singleton (no import side effects); `get_swap_manager()` kept | import creates no directory; swap re-entrancy test | | ☐ |
| S4.3 | `core/history.py`: `History(store)` push/undo/redo/close/pinning, owns its ids, `weakref.finalize`, idempotent close, accepts ndarray and swap-id entries (absorbs S1.6 if not done) | S4.1 green unchanged | | ☐ |
| S4.4 | `core/metadata.py`: strata, `_merge_meta`, `_strip_replay_keys`, `_note_stars_removed`, one `header()`/`wcs()`/`set_header()` accessor with a documented priority; `process_cli._Doc` reuses the merge. Readers keep their own priority via a parameter at first. | merge table: every key × None/value | | ☐ |
| S4.5 | `core/document.py` `Document` (image, metadata, masks, active_mask_id, uid, dirty, op log, History, `apply_edit` with `on_changed` callbacks, replay preset from an injected provider); `ImageDocument(QObject)` wraps it, forwards properties, emits `changed`; `isinstance(doc, ImageDocument)` still true | S4.1 green on both classes; `core.document` imports with PyQt6 blocked | | ☐ |
| S4.6 | `ActiveDocumentService` (Qt-free, set from `subWindowActivated`); `DocManager.get_active_document` delegates and still returns `_DocProxy` | active doc follows activation; closing clears it; ROI preview unchanged | | ☐ |
| S4.7 | `apply_result` targets `core.Document`; process_cli runs without a stub QWidget for migrated tools | CLI `process` with PyQt6 blocked | | ☐ |
| S4.8 | Clean-up: remove `LiveViewDocument`, `wrap_document_for_view`, `commit_active_preview_to_parent` (no callers) and the dead ROI branch in `ImageDocument.apply_edit`, after grepping `headless_utils.py`, `ops/scripts.py:464`, `header_viewer.py:103` | stage tier | | ☐ |

Header readers that disagree on priority (switch one per PR after S4.4): `_pick_header_for_save` (:2084), `save_document` (:4435), `_snapshot_header_for_metadata`, `wcs_update._get_header_from_meta`, `unwarp.get_doc_header`, `star_alignment._doc_header_or_wcs`, `image_peeker_pro._header_from_meta`, `magnitude_tool:3467`, `copyastro:129`, `export_fits.resolve_header_for_export`, `finder_chart._best_header_from_meta`. Known data-loss cases to pin first: undo past a crop leaves sticky post-crop WCS over a pre-crop header; direct header edits (`fitsmodifier.py:420`) lost on undo.

---

## S5 · App services

Why: tools find the app by walking parents and probing attribute names (~32 finders, 24 inline loops, 148 MainWindow names used outside `gui/`, 90 of them private).

| Id | Work | Tests | PR | ☐ |
|---|---|---|---|---|
| S5.1 | `app_context.py`: Protocol services `documents`, `selection`, `log` (thread-safe via `LogBus`), `history` (remember/last), `settings`, `jobs`, `ui`; `MainWindowAdapter(mw)` late-binds every call (DocManager is rebuilt); one `get_app_context(widget=None)` (registered context first, then legacy walk); register in MainWindow and in `process_cli._make_main_stub` (which already exposes exactly `doc_manager`, `docman`, `_log`, `_active_doc`) | adapter delegates each method; same context from child and top level | | ☐ |
| S5.2 | `apply_result._after_apply` / `run_core_on_document` take `ctx`; shim wraps a main window (removes the parent walk for `remember_last_headless_command`, `apply_result.py:181`) | fake context records log + replay entry, no widget | | ☐ |
| S5.3… | One module per PR, worst first: `function_bundle`, `view_bundle`, `star_alignment`, `shortcuts`, then the 51 `_log` files, then the 28 `_remember_last_headless_command` files | per module: dialog opens with `FakeContext` and no main window; Apply edits + logs once; ratchet: finder count and `topLevelWidgets()` count never grow | | ☐ |
| S5.8 | Settings facade: `StoreId` enum for the 6 stores (`SetiAstro/Seti Astro Suite Pro` default, `SetiAstro/SASpro` 16 sites, `SetiAstro/SetiAstroSuitePro`, `SetiAstro/SASpro-CLI`, legacy `Seti Astro/Seti Astro Suite`, `QtProject`), all through the sandbox-aware `named_settings()`; `Key[T]` declarations with aliases; reads check aliases, writes go to the primary, nothing deleted; `snapshot(keys)` fills `ToolContext.settings`; `identity()` for worker initializers | seed a temp INI with today's keys → same values; every old key still present after migration; worker sees parent's sandbox value (fails today for `live_stack_worker.init_worker`) | | ☐ |
| S5.9 | Settings key ratchet: scan `.value("…"` literals; fail on undeclared new keys and conflicting defaults | fast tier | | ☐ |
| S5.10 | `JobRunner`: `submit(fn(ctx), kind=thread|process)`, `run_blocking` (= `async_task.run_async_blocking`), `shutdown` (= `thread_keeper.stop_all_for_quit`); progress returns False on cancel; adapters for existing QThreads | cancel mid-job → state cancelled, `shutdown` joins | | ☐ |
| S5.11 | Rename private MainWindow attributes only when external use reaches 0 | grep ratchet at 0 | | ☐ |

---

## S6 · Image I/O and shared kernels

Why: shared helpers exist, but tools keep copies that have drifted apart.

**Update 2026-12-12 (3cd130b1):** Frank did the I/O part his way. The Qt classes went to `legacy/image_manager_qt.py`, and `astropy.wcs` and `color_space_manager` are imported lazily. `legacy.image_manager` now imports without Qt (F-002), and loader import time went from 1,040 ms to 260 ms. He declined moving the existing loader into `core/io` ("loses history and collides with ongoing work"). So S6.2–S6.4 are replaced by S6.1 (the I/O goldens, still needed) and S6.2′ (keep it Qt-free with a test).

| Id | Work | Tests | Pixel change? | PR | ☐ |
|---|---|---|---|---|---|
| S6.1 | I/O goldens in saspro-tests: round trips per format/depth, headers, ROWORDER flip + WCS, BAYERPAT from a secondary HDU, XISF FITSKeywords + SIP, multi-extension bundle, NaN policy, recovery path, min-max i8/i16/i32 normalisation (riskiest) | green on `dev` | no | — | ☐ |
| S6.2 | ~~Move I/O to `core/io`~~ | — | — | — | ✕ declined by Frank (moving existing code); done in place upstream |
| S6.2′ | `test_io_loads_without_qt` in the fast tier, so `legacy.image_manager` stays Qt-free | fast tier | no | — | ☐ |
| S6.3 | `ImageManager`/`MaskManager` split out of the loader; colour-space import made lazy | — | no | 3cd130b1 | ☑ upstream |
| S6.4 | ~~Repoint importers~~: no longer needed, since the old path is Qt-free | — | — | — | ✕ not needed |
| S6.5 | `mfdeconv_core.py`: the 67 defs identical in all 3 files + 10 identical in 2 (~4k lines), re-imported by all three | synthetic 3-frame run per engine unchanged | no | | ☐ |
| S6.6 | sep plumbing into `sep_tiled` (pixstack, rng seeding — 3 drifted `_seed_sep_rng`, waterfall) | star lists unchanged on fixtures | no (inferred) | | ☐ |
| S6.7 | Header → WCS: one `celestial_wcs(hdr)` in `core/io/wcs.py`; replace ~8 copies one per PR | SIP header fixture | small | | ☐ |
| S6.8 | Mask blend: canonical `widgets/image_utils.blend_with_mask` → core; replace copies per tool (clip vs no clip differs for HDR > 1) | per-tool golden | **yes** | | ☐ |
| S6.9 | Stretch: Cosmic Clarity engines share the guarded `_stretch_guard` version; others onto `imageops/stretch.py` | per-engine golden on full-disc and deep-sky frames | **yes** | | ☐ |
| S6.10 | mfdeconv drifted defs: adopt base fixes (convolution crop) in cudnn/sport one def per PR | engine goldens | **yes** | | ☐ |
| S6.11 | Science readers (`calibration_io.read_fits_fast`, stacking fast paths, mfdeconv `_load_image_array`) → one shared `read_raw_adu` (location per D2). The stacking fast paths wait for S7. | ADU values unchanged | no | | ☐ |
| S6.12 | Cheap Qt-free wins: `blink_fast_read`, `cosmicclarity_headless`, `crop_preset` (check again: some may already be free after 3cd130b1) | Qt-blocked import tests | no | | ☐ |

---

## S7 · Programs within the program: stacking suite, SFCC, WIMI (last, after asking)

**Start only when** S2–S5 have merged without a regression and Frank agrees (R14). Until then, findings inside these modules are reported to Frank, not fixed by us. Before starting, make a `generate-visual-plan` page per program, built from a fresh exploration, because these line numbers will be months old.

Why (stacking): 45k lines, one class with 584 methods, about 1 commit a day. Split only where he is not working, as flat `stacking_<topic>.py` modules with re-exports and thin wrapper methods. Do not use `STACKING_SUITE_REFACTOR_REFERENCE.md`'s package plan (stale: line numbers off by ~25k, would break imports).

| Id | Work | Recent churn | Tests | PR | ☐ |
|---|---|---|---|---|---|
| S7.0 | Optional: delete the dead ABE copy (`stacking_suite.py:2101-2800`, reachable only from itself; live path imports `gradient_abe`); point the regression test at `gradient_abe` | 0 | stacking regression | | ☐ |
| S7.1 | `stacking_rejection.py`: rejection-map I/O (`_rej_code_np`, `_accumulate/_keep_tile_rejections`, `build_rejection_layers`, `_save_master_with_rejection_layers`), NumPy `*_weighted_np` kernels (SS:4487-4844), `_tile_grid`, `_read_tile_stack`; re-export in SS | 0–1 lines in 30 days | add kernel tests (sigma, kappa, ESD, biweight, winsorized, trimmed) **before** the move; tests patch the new module | | ☐ |
| S7.2 | `integrate_group(files, weights, cfg: RejectionConfig, *, rej_sink, status_cb, cancel_cb, settings_get)` from `normal_integration_with_rejection` + low-RAM path; method becomes a wrapper | 72/695 | existing integration tests via the wrapper + direct tests | | ☐ |
| S7.3 | `drizzle_stack_one_group` as a function with `cfa_active: bool` (removes the off-thread `cfa_drizzle_cb.isChecked()` at SS:43443); output-naming helpers as a small protocol | 145/754 | identity drizzle test + a scale-2 case | | ☐ |
| S7.4 | Later, only after asking: calibration and registration stages | high | needs real-data regression set | | ☐ |

| S7.5 | SFCC: split the catalogue/fit maths from the dialog (`sfcc.py`); SFCC preset no longer builds a hidden dialog (`spectral_calibration_preset`) | — | goldens on a fixture with Gaia XP data | | ☐ |
| S7.6 | WIMI: separate catalogue queries and matching (`wimi_sources`, `wimi_search`) from panels | — | offline catalogue fixtures | | ☐ |
| S7.7 | `star_alignment` / star_register as tools (from S3.6) | — | path matrix | | ☐ |

Not now: `register_images`, `calibrate_lights`, `integrate_registered_images`, `open_stacking_settings` (49–56% of lines changed since August).

---

## S8 · Keep it separated: runtime-coupling ratchets

Frank's point: the coupling happens at run time, and an import contract can't see it. So the checks count runtime coupling and only let the numbers fall.

| Id | Work | ☐ |
|---|---|---|
| S8.1 | Fast-tier ratchet on `metrics.sh` counts: finders, `topLevelWidgets()` in tools, `getattr(<main window>, …)`, `QMessageBox` in headless paths, undeclared settings keys. Each may only fall. The allowlist file lives in `tests/`. | ☐ |
| S8.2 | Qt-blocked import tests for every Core and Tools module (a subprocess with PyQt6 blocked), the runtime check of the layering | ☐ |
| S8.3 | Remove the legacy tables that are now generated: the `command_ids` alias dict becomes data, `ops/commands.py` registry-only, the History label table generated | ☐ |

---

## 9. Metrics

`scripts/metrics.sh [ref]` recomputes these numbers. Add a column at each stage end and paste the full output into `PROGRESS.md`. The runtime-coupling rows are the main measure of separation (Frank's point). The import-cycle row is context only.

| Metric | 3cd130b1 (baseline) | After S2 | After S3 | After S4–S5 | Target |
|---|---|---|---|---|---|
| `if cid` branches in `_handle_command_drop_impl` | 81 | | | | ≤ 5 |
| `if` branches in `replay_last_action_on_base` | 51 | | | | 1 registry call |
| Tools with a ToolSpec | 20 | | | | all non-interactive |
| Main-window finder functions | 25 | | | | 1 (`get_app_context`) |
| `topLevelWidgets()` calls | 32 | | | | 0 in tools |
| `getattr(<main window>, …)` calls | 431 | | | | falling every stage |
| `QSettings(` sites | 532 | | | | 1 facade |
| `except Exception` | 9,096 | | | | (watch only) |
| Lines in Qt-free modules | 105k (18%) | | | | > 50% |
| Largest import cycle, counting function-local imports (context only) | 172 modules | | | | UI only |
| fast tier runtime | — | | | | < 60 s |

The baseline counts were taken with `metrics.sh`, so later columns are directly comparable. Draft 1 used other methods, so its numbers (82 branches, about 32 finders) differ a little.

---

## 10. Risks

| Risk | Mitigation |
|---|---|
| We block Frank: he hits a conflict, or has to learn a new pattern | §1.2 loop: we rebase or redo, never him. R2 (the old way keeps working). R10 (hot zones, PR limits). |
| Frank can't find things | R5 re-exports keep the old paths; R6 "What moved where" in every PR. Offer him `CODEMAP.md` if he ever wants it (D9). |
| Our facts go stale under his daily changes | Loop step 3 (check again before starting); `sync.sh` watch list; nightly CI against `origin/dev`; monthly plan-review page |
| He rewrites or reverts a PR | Small PRs; a before/after page for structural ones; ask before each stage |
| Saved shortcuts, bundles or histories stop resolving | R7; persisted-format fixtures |
| A golden re-record hides a bug | R13 |
| Pixel changes from kernel consolidation | Separate behaviour PRs with before/after numbers; Frank approves (D4) |
| Thread or GC deadlocks in history | `weakref.finalize`, idempotent close, re-entrancy test (S4) |
| Translations lost by moving code | R9 |

---

## 11. Next steps

**Goal (user, 2026-12-13): finish all of S2 (S2.1–S2.7) on the fork and push it.** The user does the final review before anyone decides to open an upstream PR. Nothing goes upstream until then.

1. S2.1–S2.7 on fork branch `refactor/S2-dispatch`, one commit (or a short run of commits) per item (D14), each with its tests in `refactor-hq/tests` and both tiers green.
   - S2.3 is now one path per tool (D15): S2.3a (one replay record, built) → S2.3b (the runner, one commit per tool with a parity test across every entry point) → S2.3c (delete helpers and branches). S2.7 follows the same rule: dialog values into the ToolSpec, both Curves spellings accepted.
2. Push the branch and the tracking files; S2 page updated to "built".
3. User review → decide how to split it into upstream PRs (R10, one open at a time).

---

## 12. Decisions

| Id | Question | Answer / recommendation | State |
|---|---|---|---|
| D1 | Where do tests live? | Private, on `refactor-hq`. Frank untracks tests on purpose. | ☑ decided 2026-12-12 |
| D2 | Where do **new** Qt-free files go (Document, History, AppContext): next to the code they split from, or a new `core/` subpackage? | **Our choice (review, 2026-12-12): a new `core/` subpackage.** Propose it to Frank with the S4 plan page before the first S4 PR; if he says no, fall back to (a). Background: What he declined is narrower: moving the **existing** 5k-line loader into `core.io`, because "that loses history and collides with ongoing work" (his reply to draft 1, under "What I did: step 4, in a smaller form"). New files have no history to lose. Both options are possible: (a) next to the code, as his `image_manager_qt` split did; (b) a `core/` subpackage, like the `tool_cores/` and `tool_specs/` packages he already accepted. Why (b): new files lose no history, and he accepted `tool_cores/`. Existing modules never move either way (R5). | ◐ ours decided; Frank to confirm |
| D3 | How do we enforce the layers? | Runtime-coupling ratchets on the fork (S8), not import-linter upstream | ☑ |
| D4 | Who approves pixel-changing consolidation (S6.8–S6.10) and golden re-records? | Frank, per PR, with before/after numbers (review, 2026-12-12) | ☑ |
| D5 | Upstream `SASPRO_TEST_MODE` hook? | No. It stays on the fork (user, 2026-12-12); the harness covers runs against upstream. Earlier answer (review): ask Frank. | ☑ 2026-12-12 |
| D6 | Stacking settings with conflicting defaults (S1.10): which value is right? | Frank, per key | ask |
| D7 | Canonical ids for Aberration AI, SyQon and Cosmic Clarity | `aberration_ai` → `aberrationai` done upstream. For the others, keep the UI's spelling and alias the other. | ◐ |
| D8 | Where the plan, tests and pages live | Orphan branch `refactor-hq` on the fork | ☑ 2026-12-12 |
| D9 | Send the code map (`CLAUDE.md` + README rows) upstream? | No. It is for us and guides the refactor. Kept as `CODEMAP.md` on `refactor-hq`. Offer it to Frank later only if he asks where things are. | ☑ 2026-12-12 |
| D10 | How many of our PRs may be open upstream at once? | One (review, 2026-12-12) | ☑ |
| D11 | Which stage comes first after S0 and S1? | S2, the dispatcher. `main_window.py` is quiet for Frank right now (F-008). | ☑ |
| D12 | How are the S1 bug fixes sent? | **One PR for all of S1, one fix per commit** (user, 2026-12-12). An exception to R3/R4 for small, independent bug fixes: each commit stays reviewable alone and can be reverted alone. S1.10 stays report-only. | ☑ 2026-12-12 |
| D13 | May the S1 PR open while #164 is still open? | **Yes, once** (user, 2026-12-12): the fixes are unrelated and touch different files, so Frank can review and merge them in any order. An exception to D10/R10 for these two PRs only; R10 holds again after. | ☑ 2026-12-12 |
| D14 | How is S2 built? | **One fork branch, `refactor/S2-dispatch`, one commit per item; all of S2 is pushed before any PR. The user reviews it all, then we decide the PR split** (user, 2026-12-13). S2.1 choices (user, 2026-12-13): the 25 ToolSpec-only CLI words stay command-line only; `histogram` stays the histogram viewer in the GUI and Levels on the command line. | ☑ 2026-12-13 |
| D15 | What does S2.3 build? | **One path per tool, whatever starts it** (user, 2026-12-14): "no matter how the tool was invoked, they should always produce the same output, respect the masks and save the replay logs the same way". The dialog's Apply is the reference (Frank's dc580287 rule: one calculation per tool for preview, Apply, Replay, shortcuts, drops, scripts and `process`). Every entry point calls the one runner; the runner reads source and mask by one declared rule, commits one undo step, records Replay once and logs once. Pixel changes against today are listed per tool for Frank (D4). Built as S2.3a (one replay record) → S2.3b (runner + per-tool parity, one commit per tool) → S2.3c (delete the per-tool helpers and drop/replay branches). A larger S2 than planned (user, 2026-12-14: "I like your proposal on how to build it even if it's a larger S2"). | ☑ 2026-12-14 |

---

## 13. Sources

- Draft 1: exploration of `dev` @ faeb859a by seven read-only agents, with the key claims checked again by hand. That covered the tool inventory, dispatch and persisted formats, the document model, the main window and settings, I/O and kernels, the test suites (run against `dev`), the stacking suite and Frank's workflow.
- Draft 2: Frank's two replies (2026-12-12), commit 3cd130b1, and `metrics.sh` and `hotzones.sh` run on 3cd130b1.
- Test runs at faeb859a: characterization 179 pass / 16 fail (all intended); tool_layer 309 / 10 (all intended or obsolete); local 18 / 5 (3 stale fakes, 2 from the classifier bug).
