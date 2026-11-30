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

Version or patch mismatch between:

- `bbaexport.py` (used to generate `.bba` on w3070)
- `bbasm` (used to convert `.bba` → `.bin` on macOS)
- `nextpnr-xilinx` build (used for PnR on macOS)
- openXC7 / prjxray database version

The `.bba` was generated on Linux (w3070) and processed by `bbasm` built on macOS — toolchain mismatch is the likely cause.

## Unblock paths (one of)

1. **Compatible `nextpnr-xilinx` build on `w3070`** — same openXC7/prjxray database and patches used to generate the `.bba`. Rebuild nextpnr-xilinx and `bbasm` on w3070, then re-run `bbasm` against the existing `.bba`.
2. **Prebuilt Linux x86_64 `nextpnr-xilinx` binary** — compatible with the current `.bba` format.
3. **Rebuild `.bba` and `.bin` with the same toolchain** — re-export `.bba` and re-convert with matching `bbaexport.py`/`bbasm` versions.
4. **Separate Linux build host** — with network access, disk space, and compiler toolchain (`gcc`, `g++`, `make`, `cmake`).

## Unblocked path (when available)

```text
bbaexport.py  → .bba       (already done, 978 MB)
bbasm         → .bin       (must be redone with matching toolchain)
chipdb --test → PASS       (currently FAILS)
nextpnr-xilinx → PnR       (blocked until chipdb --test passes)
fasm2frames   → frames
xc7frames2bit → own .bit   (target: counter25 on xc7a200tfbg484-2)
```

## Rule

Do not retry blind PnR runs until `chipdb --test` passes.
Do not present the existing `.bit` (ternary_mac_demo_top) as evidence of B1 PnR — it is tooling evidence only, not design-specific PnR.