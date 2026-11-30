# B1 Bridge — Synthesis Evidence Summary

Status: B1_SYNTH_PASS_EVIDENCED
Bridge: tiny model -> B1 (tiny-mlp-v1, 6→32→256, B1 sign-quantized {-1,+1})

## 1. .t27 spec typecheck

```
t27c check golden-bridge/exported/tiny_mlp_b1.t27
Typecheck OK (0 errors, 0 warnings)
```
- spec: `golden-bridge/exported/tiny_mlp_b1.t27` (9988 lines, 256 rows baked)
- sha256: `0a3458ad69a64677d64ee8e03520d84471bd74c03f944cb428fba57c06fe4ba9`
- tool: t27c 0.5.2

## 2. t27c → Verilog

```
t27c gen-verilog golden-bridge/exported/tiny_mlp_b1.t27 > golden-bridge/exported/tiny_mlp_b1.v
```
- raw output: 11099 lines, monolithic `on_comb` with 256 nested `if (sel == k)`
- Yosys on raw output: `PROC_DLATCH` segfault, rc=139

## 3. Restructured Verilog (generated, not hand-edited)

Generator: `golden-bridge/exported/gen_restructured_verilog.py`
Output: `golden-bridge/exported/tiny_mlp_b1_restructured.v` (20795 lines)
sha256: `e5d05e0acd1d3330664aa3958925c9bf60048e7a31f502dafb95793d883593e5`

Structure:
- `abyte` + `h0`..`h31` functions (verbatim from t27c output, Icarus-verified)
- `row0`..`row255` functions (one per output row, real quantized weights baked)
- continuous `assign` per neuron/row (no processes)
- flat ternary mux on `sel` (replaces the monolithic 256-level nested `if`)

## 4. Icarus simulation — BITEXACT PASS

```
iverilog -g2012 -o tb tb_tiny_mlp_b1.v tiny_mlp_b1_restructured.v && vvp tb
TOTAL: 16384 tests, 0 errors
BITEXACT PASS: all 16384 vectors match golden model
```
- vectors: 64 inputs × all 256 rows = 16384
- source: `golden-bridge/tiny_mlp_reference.py` forward_x (BIAS_SCALE=256)
- result: **16384/16384, 0 errors**
- tool: Icarus Verilog 12.0 (stable)

## 5. Yosys synth_xilinx — PASSED

```
yosys -p 'read_verilog -sv tiny_mlp_b1_restructured.v; synth_xilinx -top TinyMLPB1'
```
- tool: Yosys 0.67+post (git sha1 b8e7da6f40ae8f552c116bf6c359b07c6533e159)
- rc: **0**
- time: 594.12 s (93% in ABC technology mapping)
- MEM peak: 1183.55 MB

Final `stat` (after techmap):
```
133532 cells
  59   IBUF
 1190   INV
 2192   LUT1
 24889  LUT2
 86056  LUT3
  5194  LUT4
  3296  LUT5
 10639  LUT6
   17   OBUF
 2293  CARRY4
 2277  MUXF7
 1129  MUXF8
5699 submodules
```
- Estimated number of LCs: **105185**
- `check` pass: **Found and reported 0 problems.** (`check_problems=0`)

Full log: `golden-bridge/evidence/yosys_restructured_full.log` (sha256 `7eb6fa7438bdeb34a41b5bbad94e47080f3a07f6de0c545b73621d9666d5137c`)

## 6. Manifest

`golden-bridge/exported/tiny_mlp_gen_manifest.json` — full command/version/hash record.

## 7. PnR readiness

Status: NOT_STARTED
- nextpnr-xilinx / bbsm toolchain match (single source commit bc9b234): unconfirmed
- `.bba` / `.bin` regenerated in same environment: unconfirmed
- `chipdb --test` = PASS: unconfirmed
- Minimal PnR smoke on small known design: not done
- B1 top PnR / FASM / .bit / board smoke: not done
