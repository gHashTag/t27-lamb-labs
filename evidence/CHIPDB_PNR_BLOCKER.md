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

| Artifact | Size | SHA-256 |
|---|---|---|
| `xc7a200t.bba` | 978,648,324 bytes | `21b90d5d8e262ac3effd1fd0b72ffb050a25c0743f48eff86d289e17d7982b7e` |
| `xc7a200t.bin` | 331,359,856 bytes | `3f05e8b4f9f9d4538f190d684b6cc38d62451f44f5a61c7e5262761ad4d96517` |

The `.bba` terminates correctly (`.pop` marker present). The `.bin` is produced but fails internal wire-name consistency validation.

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