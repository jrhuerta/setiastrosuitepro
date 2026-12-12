# Progress log

Newest first. Each entry has a date, the upstream sha, and the plan item ids. Every Friday (or at a stage end) a **weekly report** goes at the top, using the template at the bottom of this file. It becomes the recap page sent to Frank.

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
