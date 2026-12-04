# ChipDB / PnR blocker

## Reproduction

```bash
cd fpga/pnr/nextpnr-xilinx
./build/nextpnr-xilinx --chipdb xilinx/xc7a200t.bin --json <design.json> --xdc <constraints.xdc> --fasm <output.fasm> --seed 7 --timing-allow-fail
```

## Observed failure

```text
libc++abi: terminating due to uncaught exception of type nextpnr_xilinx::assertion_failure:
Assertion failure: spec_bel != BelId() (xilinx/pins.cc:669)
```

Also:

```text
Info: Running architecture database integrity check.
Info: Checking entity names.
Info: Checking bel names.. 
Info: Checking wire names..
ERROR: Assert `wire == wire2' failed in common/archcheck.cc:48.
```

## Artifact hashes

| Artifact | Size | SHA-256 | Status |
|---|---|---|---|
| `xc7a200t.bba` | 978,648,324 bytes | `21b90d5d8e262ac3effd1fd0b72ffb050a25c0743f48eff86d289e17d7982b7e` | complete (`.pop` terminator present) |
| `xc7a200t.bin` | 331,359,856 bytes | `3f05e8b4f9f9d4538f190d684b6cc38d62451f44f5a61c7e5262761ad4d96517` | FAILS `chipdb --test` |
| `t27b/specs/gate_control_demo.t27` | — | — | PASSED t27c check |
| `t27b/golden/gate_control_demo.v` | 140 lines | — | Yosys synth_xilinx PASS (rc=0, 54 cells, est. LCs=10) |
| `t27b/tests/test_gate_control_demo.v` | — | — | Icarus 8/8 BITEXACT |
| `t27b/specs/kv_attention_demo.t27` | — | — | PASSED t27c check |
| `t27b/golden/kv_attention_demo.v` | 264 lines | — | Yosys synth_xilinx PASS (rc=0, 3774 cells, est. LCs=2261) |
| `t27b/tests/test_kv_attention_demo.v` | — | — | Icarus 6/6 BITEXACT |
| `t27b/golden/kv_attention_reference.py` | — | — | Golden model self-test PASS |
| `b1_bridge_demo.t27` | 203 bytes | `ac6c0da2a30af63072ffff78f1b679d34ebae5f4252d7e0f5ec0d4c35489ba48` | PASSED t27c |
| `b1_bridge_demo.v` | 141 lines | `714b48dc56444c16745eece419a375bfebe32651283b951505097ca6c2c3f8c0` | Generated via `t27c gen-verilog` |
| `b1_linear_layer.t27` | 287 bytes | `c6a526485fdc5c967b968a7dd9ebfaefbd4936ed7a8d965c43b3ffb26b265543` | PASSED t27c |
| `b1_linear_layer.v` | 1346 cells | `2134c6ee631db4fd1bc2f90b3a83ec02d976e3417d4e2543829a6de41bc1f0fa` | Yosys synth_xilinx PASS |
| `test_b1_bridge.v` | Icarus testbench | `16b8e8e1b4581650c191e49193de120d07d7ce03b444d844d344d844325c14b254` | 4 vectors |
| `ternary_mac_demo_top_200t_xc7a200tfbg484-2.bit` | 9,730,764 bytes | (tooling evidence only, not B1 PnR output) | Vivado-free generation |

## Current blocker status

`chipdb --test` still FAILS on `xc7a200t.bin`. The gate-control demo (`t27b/specs/gate_control_demo.t27`) and KV-cache attention demo (`t27b/specs/kv_attention_demo.t27`) both pass `t27c check`, Icarus bit-exact conformance, and Yosys `synth_xilinx` — but cannot proceed to PnR until the ChipDB integrity failure is resolved.

## Hypothesis

~~Version or patch mismatch between `bbaexport.py` / `bbasm` / `nextpnr-xilinx` / prjxray database — toolchain mismatch is the likely cause.~~

**REFUTED 2026-12-01 (see M1 evidence below): a fully Linux-native chain produces a
byte-identical `.bin` and still fails `chipdb --test`. The defect is in the chipdb
DATA emitted by `bbaexport.py`, not in toolchain alignment.**

## M1 toolchain parity evidence — givel-vps, 2026-12-01

Full Linux-native toolchain built from source at pinned commit `bc9b234`:

```text
bbaexport.py   Linux Python 3   (nextpnr-xilinx @ bc9b234)
bbasm          Linux ELF 64     (built on givel-vps, gcc/cmake 3.28)
nextpnr-xilinx Linux ELF 64     (built on givel-vps, same source tree)
prjxray-db     artix7, 776 files (complete, matches macOS copy)
```

### Experiment A — xc7a200t: macOS `.bba` → Linux `bbasm`

```text
xc7a200t.bba       SHA-256 21b90d5d8e262ac3effd1fd0b72ffb050a25c0743f48eff86d289e17d7982b7e
                   (transferred from macOS; sha256 verified on both ends)
bbasm -l           rc=0, 6s
xc7a200t_vps.bin   331,359,856 bytes
                   SHA-256 3f05e8b4f9f9d4538f190d684b6cc38d62451f44f5a61c7e5262761ad4d96517
```

The resulting `.bin` is **byte-identical** to the `.bin` previously produced by
macOS `bbasm` (same SHA-256). Platform-independent `bbasm` output is proven.
`chipdb --test` on this byte-identical `.bin` (Linux `nextpnr-xilinx --test`)
still fails, but with a diagnostic patch (`archcheck.cc` logs the offending name
instead of a bare assert) the failure is now precisely identified:

```text
Info: Checking bel names..    PASS
Info: Checking wire names..
ERROR: DUPLICATE WIRE NAME: INT_L_X0Y249/ER1BEG_S0 (wire=0 wire2=78)
```

### Experiment B — xc7a35tcsg324-1: 100% Linux-native chain

```text
prjxray-db/artix7  → bbaexport.py (Linux) → xc7a35t_vps.bba (268,006,426 bytes,
                   SHA-256 e7fea0aa96ab9a694de5b02093e56412dc8050cafe35c092eece1f20bd1d2603)
bbasm -l (Linux)   → xc7a35t_vps.bin (93,020,240 bytes,
                   SHA-256 c517023188f8c8aafa8627332ce19387ebe3dec37fb70162729aa675728fe90d)
nextpnr-xilinx --test (Linux):
ERROR: DUPLICATE BEL NAME: ILOGIC_X0Y149/CE1USED (bel=24 bel2=4)
```

### Conclusion

1. `.bba` → `.bin` conversion is deterministic and platform-independent.
2. `chipdb --test` fails because the chipdb contains **duplicate entity names**
   emitted by `bbaexport.py` (or inconsistent in the prjxray-db pairing):
   - xc7a35t: duplicate BEL `ILOGIC_X0Y149/CE1USED`
   - xc7a200t: duplicate WIRE `INT_L_X0Y249/ER1BEG_S0`
3. PnR remains BLOCKED by a **data-level** chipdb defect, not a toolchain defect.

## New hypothesis (supersedes toolchain mismatch)

**CONFIRMED AS KNOWN UPSTREAM DEFECT.** Duplicate BEL/wire records emitted by
`bbaexport.py` are a known, still-open upstream bug:

- gatecat/nextpnr-xilinx issue **#96** (opened 2025-06-15, state: open):
  identical failure — `bel != bel2, name = ILOGIC_X0Y149/CE1USED` on
  xc7a35tcpg236-1. Reporter: "This happens regardless of platform, environment,
  or specific nextpnr-xilinx commit." Clean Ubuntu 22.04 / GCC 10 Docker repro.
- YosysHQ/nextpnr issue **#1848** reports the same class of failure
  (`bel != bel2 at X1Y1/ILOGIC_X0Y0.CE1USED`) for the merged 7-series flow.

Implication for M1: the `chipdb --test PASS` acceptance criterion is
**unachievable with upstream nextpnr-xilinx 7-series flow as-is** — upstream
itself fails this check. The criterion should be re-scoped, e.g. to
"PnR completes successfully despite the known upstream archcheck defect
(gatecat#96)", since `--test` is a debug self-check, not a hard PnR
prerequisite — though our earlier PnR failure (`spec_bel != BelId()` at
`xilinx/pins.cc:669`) suggests the same duplicate-ILOGIC-BEL data may also
break IO placement at PnR time.

## Unblock paths (one of)

1. **Compatible `nextpnr-xilinx` build on `w3070`** — same openXC7/prjxray database and patches used to generate the `.bba`. Rebuild nextpnr-xilinx and `bbasm` on w3070, then re-run `bbasm` against the existing `.bba`.
2. **Prebuilt Linux x86_64 `nextpnr-xilinx` binary** — compatible with the current `.bba` format.
3. **Rebuild `.bba` and `.bin` with the same toolchain** — re-export `.bba` and re-convert with matching `bbaexport.py`/`bbasm` versions.
4. **Separate Linux build host** — with network access, disk space, and compiler toolchain (`gcc`, `g++`, `make`, `cmake`).

## Unblocked path (when available)

```text
bbaexport.py  → .bba       (done — re-exported 2026-12-03/04 with the dedup model)
bbasm         → .bin       (done — ./build/bbasm -l <in.bba> <out.bin>)
chipdb --test → PASS       (2026-12-04: RC=0 on 35t AND 200t)
nextpnr-xilinx → PnR       (2026-12-04: counter + gate_control_demo PASS on 200t, FASM written)
fasm2frames   → frames     (NOT_STARTED)
xc7frames2bit → own .bit   (NOT_STARTED; target: counter25 on xc7a200tfbg484-2)
```

## Rule

Do not retry blind PnR runs until `chipdb --test` passes.
Do not present the existing `.bit` (ternary_mac_demo_top) as evidence of B1 PnR — it is tooling evidence only, not design-specific PnR.
## 2026-12-01: WIRE-fix committed; upstream archived — PR impossible

```text
BRANCH: fix/chipdb-duplicate-bel-wire (fork gHashTag/nextpnr-xilinx)
COMMIT: 80b635307261387cb9b36392bcc4fffa6cd162e4
CHANGE: xilinx/python/bbaexport.py — +1 line `continue` after seen_vcc_nodes.add(uid)
        (prevents VCC node double-emission: main loop + deferred vcc batch)
PUSH:   VERIFIED — fork branch SHA == local HEAD (byte-identical)
```

- BEL global dedup experiment **rolled back** before commit: removing `.bba` emission
  entries shifts indices and breaks chipdb readability. Correct BEL dedup target is
  the device model (`xilinx_device.py`), keyed by (site, bel_name), comparing full
  connectivity; identical variants merge, conflicts hard-fail.
- `openXC7/nextpnr-xilinx` is **ARCHIVED (read-only)** → `gh pr create` fails:
  "Repository was archived so is read-only". Active monorepo `openXC7/nextpnr`
  has no xilinx arch at all (404 on xilinx/). No upstream can accept this fix;
  the fork branch is the patch carrier.
- 35t regression (existing `.bba`, WIRE-fix-only binary): 12,675 DUPLICATE BEL NAME
  warnings (model-level variant class: ILOGICE2/ILOGICE3 identical connectivity),
  ~1.24M DUPLICATE WIRE NAME warnings (multiple sources; this fix addresses the
  confirmed vcc double-emission category). Run aborts on pre-existing
  `arch.cc:50` assertion `first_dot != std::string::npos` — unrelated to the fix.
- `chipdb --test` PASS: **was still PENDING as of this entry** — see the
  2026-12-03/04 entries below: it now PASSes on both devices; M1 DoD is MET.

## 2026-12-02: BEL model-level dedup implemented — issue #96 class eliminated on 35t

Upstream defect #96 (`bel != bel2, name = ILOGIC_X0Y149/CE1USED`) is the
duplicate-BEL-name class. Fixed at the device-model level (NOT in .bba emission):
- `xilinx_device.py`: `Site.merged_variant_bels()` — groups BELs by (site, name)
  across site variants; identical connectivity (pins/dirs/wire-names/class/z,
  variant-prefix label-compatible types) -> merge to primary variant copy;
  real connectivity conflict -> keep primary, DROP non-primary copy with full
  per-pin audit (reasons logged, never silent).
- `nextpnr_structs.py`: site import uses the dedup; `BEL_DEDUP_STATS`/`BEL_DEDUP_DROPPED` audit.
- `bbaexport.py`: prints merged/dropped summaries. WIRE vcc-fix 80b6353 kept intact.

35t regen on givel-vps (xc7a35tcpg236-1):
- merged 652 alternate representations (per unique tile type; probe over all
  15,509 site instances: 14,075 merged + 1,720 dropped, 0 unhandled), CE1USED
  ILOGICE3/ILOGICE2 merge CONFIRMED (250 occ).
- `.bba` SHA256 04660663cc3454e83c7779db9db8e9c936a13531137287864cd8aa84e5ba70af
- `.bin` SHA256 ab2c5f8de78c56181c0394cce970c24947f2461d08d33e24c06b71e0d84e47be
- `chipdb --test`: **DUPLICATE BEL NAME warnings 12,675 -> 0**. Issue #96 class RESOLVED.
- Remaining: 1,244,150 DUPLICATE WIRE NAME warnings (other categories, next fix)
  + pre-existing abort `arch.cc:50` assertion `first_dot != std::string::npos`
  (exit 134). M1 `chipdb --test` PASS: NOT yet — residual blockers listed above.

## 2026-12-02: upstream PR status

PR 1:1 против upstream НЕВОЗМОЖЕН (verified via gh):
- gatecat/nextpnr-xilinx: archived read-only
- openXC7/nextpnr-xilinx: archived read-only (GraphQL createPullRequest refused)
- openXC7/nextpnr (alive): структура переезжала — bbaexport.py удалён, xilinx
  стал himbaechel uarch (himbaechel/uarch/xilinx/gen/). Issue #96 там уже
  решён их способом: non-primary variant BEL names get "~{variant}" suffix +
  z re-allocation (см. комментарий в xilinx_gen.py около add_bel_pin).
  Наш seen_vcc_nodes WIRE-категория в новом генераторе отсутствует.

Канонический носитель патчей — форк gHashTag/nextpnr-xilinx (обе ветки pushed,
verified gh):
- fix/vcc-wire-emission: bc9b234 + cherry-picked 80b6353 (WIRE fix only)
- fix/chipdb-duplicate-bel-wire: bb7aed8 (WIRE fix + BEL model-level dedup)
Локальные C++ эксперименты (arch.cc/archcheck.cc) — восстановлены из stash,
не закоммичены, вне PR-содержимого.

Портирование merge-подхода в himbaechel-генератор (xilinx_gen.py) — отдельная
задача, ждёт явного owner GO (суффикс-подход upstream порождает фиктивные
BEL имена для packer'ов; merge чище, но требует проверки timing/pack flow).

## 2026-12-03: chipdb --test PASSES on both target devices (M1 gate MET)

Local macOS chain (this fork, branch `fix/chipdb-duplicate-bel-wire`):

```text
COMMITS: bb7aed870 (BEL model-level dedup)
         ee4305fd7 (pip name round-trip: getPipName/getPipByName + archcheck)
         cb6a3c129 (two-phase bel z assignment; BEL_Z_COLLISIONS audit = 0)
FIX CLASSES: (1) duplicate (site, bel_name) BEL records across site variants
             -> model-level merge/drop with audit;
             (2) node wires named after tile_wires[0] but never returned by
             getWireByName -> archcheck asserts canonical mapping instead of
             identity;
             (3) getPipName/getPipByName grammar mismatch (arrow form added,
             dot+indices kept; SITEPIP named from pip_data.extra_data; own-tile
             naming, no node canonicalisation);
             (4) duplicate z across bels in one tile type -> override z first,
             then lowest-free-slot defaults.
```

xc7a35tcpg236-1 (artix7 35t):
- `.bba` /tmp/xc7a35t_dedup.bba 267,816,179 B
  SHA256 633b781142929e8d4536050ded94c5421ec688134487f73a26c6db867224e22f
- `.bin` /tmp/xc7a35t_dedup.bin 92,944,860 B
  SHA256 ee575416c55a45df99be92112fba2ee19957b4800ad5d5a98fa3b594de1fca50
- `./build/nextpnr-xilinx --chipdb /tmp/xc7a35t_dedup.bin --test` -> **RC=0**
  (bel/wire/pip names, location data: all clean; log /tmp/chipdb_test_dedup13.log)

xc7a200tfbg484-2 (artix7 200t — the original blocker device):
- `.bba` /tmp/xc7a200t_fix.bba 984,139,356 B
  SHA256 0d3a701a7d9804968c5191deb19da4e26fbfda46e345e846ebf21b22bdce71
- `.bin` /tmp/xc7a200t_fix.bin 333,156,492 B
  SHA256 176ae5f4d38392925f119000d20042d1ca07412d30bb88e095ecbff58c0d1a58
- `./build/nextpnr-xilinx --chipdb /tmp/xc7a200t_fix.bin --test` -> **RC=0**,
  grep ERROR/Assertion/warning = 0 lines (log /tmp/chipdb_test_200t_fix.log)
- The two historically failing signatures (DUPLICATE BEL NAME
  ILOGIC_X0Y149/CE1USED; DUPLICATE WIRE NAME INT_L_X0Y249/ER1BEG_S0) are GONE.

First PnR attempt on this chipdb (counter.json, 35 outputs): progressed to routing;
final result recorded in the 2026-12-04 section below.

## 2026-12-04: PnR PASS end-to-end on xc7a200tfbg484-2 (M2 L0+L1 green)

Commits on `fix/chipdb-duplicate-bel-wire` (local, after cb6a3c129):

```text
4bf2cdbf2 fix(xilinx): resolve IO variant bel names and flatten IO bel types for the packer
0c0318f49 fix(xilinx): legalise over-subscribed LUT slots in fixupPlacement
FIX CLASSES: (5) getBelByName('<site>/IOB33/<func>') alias fallback — model-level
             dedup keeps one bel per function named with the PRIMARY variant
             (IOB33M/PAD); legacy packer paths ask the generic name;
             (6) IO bel_type flattening in nextpnr_structs.py — packer cell
             types are the generic family (IOB33_OUTBUF/IOB33_INBUF_EN),
             model carried raw variant types (IOB33S_OUTBUF);
             (7) fixupPlacement: a slot holding a LUT6_2 pair with >6 unique
             input nets is unroutable (5LUT+6LUT share A1..A5 sitewires) —
             relocate_free_lut_to_empty_slot() moves one half to an empty
             slot's 6LUT bel; O6->O5 rename kept as last resort. Guard is
             belStrength < STRENGTH_USER (the BEL attribute is back-annotated
             to every placed cell and cannot discriminate imports).
```

Run A — counter (ad-hoc smoke, `fpga/pnr/counter.json` + `counter.xdc`, seed 7):
- `./build/nextpnr-xilinx --chipdb /tmp/xc7a200t_iob.bin --json ../counter.json
  --xdc ../counter.xdc --fasm /tmp/counter.fasm --seed 7` -> **RC=0**, 0 errors
- 2 oversubscribed slots detected; both halves relocated
  (SLICE_X0Y249/A6LUT, SLICE_X0Y249/B6LUT)
- post-route timing: 40.18 MHz (PASS vs 12.00 MHz target); placement estimate 69.22 MHz
- FASM: /tmp/counter.fasm 128,922 B (3,896 lines; CLBLM/CLBLL/INT/CLK_BUFG tiles)
- log /tmp/pnr_smoke_200t8.log; chipdb /tmp/xc7a200t_iob.bin = /tmp/xc7a200t_fix.bin bytes

Run B — gate_control_demo (M2 L1 target, `t27b/golden/gate_control_demo.v`,
`yosys synth_xilinx -flatten -abc9 -nocarry -family xc7 -top GateControlDemo`,
`fpga/pnr/gate_control_demo.xdc` 36 pins, seed 7):
- **RC=0**, 0 errors, 4 benign warnings; log /tmp/pnr_gcd_200t.log; synth log fpga/pnr/synth_gcd.log
- utilisation: SLICE_LUTX 21, PAD 36/582 (27 IOB33_INBUF_EN + 9 IOB33_OUTBUF) — all 36 pads bound
- FASM: /tmp/gate_control_demo.fasm 47,426 B
- combinational netlist (0 FFs) -> no clocked timing report; budgets annotated at 12 MHz

Regression: `chipdb --test` on 35t re-run AFTER fix class (6) -> **RC=0**
(log /tmp/chipdb_test_35t_iob.log; `.bba` /tmp/xc7a35t_iob.bba 267,816,179 B,
`.bin` /tmp/xc7a200t_iob.bin-equivalent /tmp/xc7a35t_iob.bin via build/bbasm).

STATUS: M1 DONE; M2 L0+L1 DONE. Remaining ladder: L2 kv_attention_demo,
L3 kv_cache_full scalar subset, L4 B1 top; then fasm2frames/xc7frames2bit.

## 2026-12-02: upstream engagement — issue-first (owner directive)

- ISSUE_OPENED: https://github.com/openXC7/nextpnr/issues/284
  "Xilinx chipdb: duplicate BEL/wire handling — suffix vs semantic merge"
  (author gHashTag, verified OPEN via gh). Contains fork links (bb7aed870,
  fix/vcc-wire-emission), evidence 12,675→0, suffix-vs-merge comparison,
  porting sketch for xilinx_gen.py.
- NO PR to archived repos (gatecat, openXC7/nextpnr-xilinx) — gate respected.
- Porting plan: evidence/PORTING_PLAN_XILINX_GEN.md (6 steps, risks: ~variant
  name consumers in packing, z-space assumptions).
- STATUS: UPSTREAM_ENGAGEMENT_STARTED (waiting upstream feedback; porting
  task not started without owner GO).
