# t27b — Gate-control layer for the open FPGA flow

`t27b` is a minimal hardware-control DSL layered on top of `.t27` specs. It
describes **managed primitives** — clock enable, reset, mux, KV-cache
operations, attention datapath — and lowers them through the same pipeline:

```
.t27b spec
  -> t27c gen-verilog
  -> Verilog
  -> Icarus bit-exact conformance
  -> Yosys synth_xilinx
  -> [PnR BLOCKED: chipdb integrity]
  -> [FASM BLOCKED]
  -> [own .bit BLOCKED]
```

## Purpose

The B1 bridge (trained model → `.t27` → Verilog → Yosys synthesis) is
**SYNTH_PASS_EVIDENCED**, but PnR is **BLOCKED** pending chipdb toolchain
parity. Rather than retrying full B1 top PnR blindly, `t27b` builds a **ladder
of provable levels**:

| Level | What it proves | Status |
|---|---|---|
| L0 | `chipdb --test` passes | BLOCKED (toolchain parity) |
| L1 | Minimal gate-control demo PnR | NOT_STARTED |
| L2 | Tiny attention / KV-cache PnR | NOT_STARTED |
| L3 | B1 top PnR | NOT_STARTED |
| L4 | FASM + own `.bit` | NOT_STARTED |
| L5 | AX7203 board smoke | NOT_STARTED |

## Gate-control primitives

| Primitive | Purpose |
|---|---|
| `gate_enable(en, val)` | Pass `val` only when `en` is asserted |
| `gate_reset(rst, val)` | Force `val` to 0 when reset is asserted |
| `gate_mux(sel, a, b)` | 2:1 multiplexer |
| `gate_clock(clk, en)` | Clock enable / gating |
| `gate_handshake(vld, rdy)` | Valid/ready protocol |
| `gate_test_mode(tm, val)` | Scan / debug mux |

## KV-cache / attention primitives

KV-cache is **runtime state**, not compile-time hardcoded weights. This is the
fundamental distinction from B1 binary weights.

| Primitive | Purpose |
|---|---|
| `kv_write(pos, k, v)` | Write K/V pair at cache position |
| `kv_read(pos)` | Read K/V pair from cache position |
| `kv_append(k, v)` | Append K/V pair to cache (append-only) |
| `kv_window(start, len)` | Sliding window over cache |
| `kv_precision(bits)` | K/V precision policy (int8, int4, ternary) |
| `kv_bank(bank_id)` | Select SRAM/BRAM bank |
| `kv_addressing(pos, head)` | Linear address = pos * d_head + channel |
| `attention_qk(q, k)` | Q dot K^T for one cache position |
| `attention_softmax(scores)` | Fixed-point softmax over scores |
| `attention_v_accum(w, v)` | Weighted sum of V values |

## Demo 1: `gate_control_demo` (L1)

`t27b/specs/gate_control_demo.t27` — an 8-bit counter with clock, reset, and
enable gating, driving an LED (MSB of counter).

| Stage | Status | Evidence |
|---|---|---|
| `t27c check` | PASSED | 0 errors, 0 warnings |
| `t27c gen-verilog` | PASSED | 140 lines of synthesizable Verilog |
| Icarus conformance | PASSED | 8 / 8 vectors bit-exact vs golden model |
| Yosys `synth_xilinx` | PASSED | `rc=0`, 54 cells, est. LCs=10, check: 0 problems |
| PnR | NOT_STARTED | Blocked: chipdb integrity failure |

## Demo 2: `kv_attention_demo` (L2)

`t27b/specs/kv_attention_demo.t27` — single-head fixed-context attention block
with explicit KV cache passed as scalar parameters.

Architecture:
- context_length = 4
- d_head = 4
- Q precision: int8
- K/V precision: int8
- Accumulator: int16
- KV policy: append-only (explicit cache pass-through)

| Stage | Status | Evidence |
|---|---|---|
| `t27c check` | PASSED | 0 errors, 2 warnings |
| `t27c gen-verilog` | PASSED | 264 lines of synthesizable Verilog |
| Icarus conformance | PASSED | 6 / 6 vectors bit-exact vs golden model |
| Yosys `synth_xilinx` | PASSED | `rc=0`, 3774 cells, est. LCs=2261, check: 0 problems |
| PnR | NOT_STARTED | Blocked: chipdb integrity failure |

**Golden model:** `t27b/golden/kv_attention_reference.py` — independent
single-head attention with Q8.8 fixed-point softmax, append-only KV cache,
bit-exact contract.

## Demo 3: `kv_cache_demo` (L2, extended)

`t27b/specs/kv_cache_demo.t27` — full KV-cache primitive set with attention
over explicit cache state.

Architecture:
- context_length = 4
- d_head = 4
- Q precision: int8
- K/V precision: int8
- Accumulator: int16
- Softmax: hard one-hot (argmax = 255/256)
- KV policy: append-only with sliding window eviction

| Stage | Status | Evidence |
|---|---|---|
| `t27c check` | PASSED | 0 errors, 12 warnings (parameter count) |
| `t27c gen-verilog` | PASSED | 549 lines of synthesizable Verilog |
| Icarus conformance | PASSED | 7 / 7 vectors bit-exact vs golden model |
| Yosys `synth_xilinx` | PASSED | `rc=0`, 3822 cells, est. LCs=2307, check: 0 problems |
| PnR | NOT_STARTED | Blocked: chipdb integrity failure |

**Golden model:** `t27b/golden/kv_cache_reference.py` — independent single-head
attention covering first token, append, full context, overflow/window, reset,
channel select, negative values.

**Evidence manifest:** `t27b/evidence/kv_cache_evidence_manifest.json` — full
command/version/hash/log record for every stage.

## Demo 4: `kv_cache_full` (L2, minimal scalar subset verified)

`t27b/specs/kv_cache_full.t27` — full KV-cache / attention primitive set with
production-shaped contract (context=128, d_head=32, 4 heads, Q/K/V int8,
accumulator int32, Q8.8 softmax). Working entry point uses minimal scalar
subset (context=4, d_head=4) due to t27c 0.5.2 scalar-parameter lowering
limit; full contract is defined in spec and golden model.

**Scope:** minimal scalar subset implemented and verified through synthesis.
Full production-shaped contract defined in spec and golden model;
bringing generated implementation up to full contract is next step.

Architecture:
- layers = 1
- heads = 4
- d_model = 128
- d_head = 32
- context = 128
- Q precision: int8
- K/V precision: int8
- Accumulator: int32
- Softmax: Q8.8 fixed-point, round-half-away
- KV policy: append-only with sliding window eviction
- Cache capacity: 16384 K values, 16384 V values

| Stage | Status | Evidence |
|---|---|---|
| `t27c check` | PASSED | 0 errors, 17 warnings (parameter count) |
| `t27c gen-verilog` | PASSED | 834 lines (minimal scalar subset: context=4, d_head=4) |
| Icarus conformance | PASSED | 7 / 7 vectors bit-exact (minimal scalar subset) |
| Yosys `synth_xilinx` | PASSED | `rc=0`, 3828 cells, est. LCs=2295 (minimal scalar subset) |
| PnR | NOT_STARTED | Blocked: chipdb integrity failure |

**Golden model:** `t27b/golden/kv_cache_full_reference.py` — independent
single-head attention covering first token, append, full context,
overflow/window eviction, reset, channel select, negative values, and all
20 primitives (context=128, d_head=32, 4 heads).

**Evidence manifest:** `t27b/evidence/kv_cache_full_evidence_manifest.json` —
full command/version/hash/log record for every stage.

## KV-cache vs weights principle

```
weights  = compile-time constant  -> hardcoded into silicon (B1 track)
KV cache = runtime state          -> memory subsystem, scheduler, precision contract
```

Weights solve the **compute** side; KV-cache solves the **memory** side
(banking, bandwidth, context policy, bit-exact rounding). Both need the same
verification discipline: golden model → `.t27` → t27c → Verilog → Icarus → Yosys.

## Reproduce

```bash
# Demo 1: gate_control_demo
t27c check t27b/specs/gate_control_demo.t27
t27c gen-verilog t27b/specs/gate_control_demo.t27 > /tmp/gcd.v
iverilog -g2012 -o /tmp/tb_gcd t27b/tests/test_gate_control_demo.v /tmp/gcd.v
vvp /tmp/tb_gcd
yosys -p 'read_verilog -sv /tmp/gcd.v; synth_xilinx -top GateControlDemo'

# Demo 2: kv_attention_demo
t27c check t27b/specs/kv_attention_demo.t27
t27c gen-verilog t27b/specs/kv_attention_demo.t27 > /tmp/kvad.v
iverilog -g2012 -o /tmp/tb_kvad t27b/tests/test_kv_attention_demo.v /tmp/kvad.v
vvp /tmp/tb_kvad
yosys -p 'read_verilog -sv /tmp/kvad.v; synth_xilinx -top KvAttentionDemo4x4'

# Demo 3: kv_cache_demo
t27c check t27b/specs/kv_cache_demo.t27
t27c gen-verilog t27b/specs/kv_cache_demo.t27 > /tmp/kvcache.v
iverilog -g2012 -o /tmp/tb_kvcache t27b/tests/test_kv_cache_demo.v /tmp/kvcache.v
vvp /tmp/tb_kvcache
yosys -p 'read_verilog -sv /tmp/kvcache.v; synth_xilinx -top KvCacheDemo4x4'

# Golden model
python3 t27b/golden/kv_cache_reference.py
```

## Rule

No hand-written Verilog. All datapath and control logic must be expressed in
`.t27` specs and lowered by `t27c`. If `t27c` cannot express a required
primitive (e.g. full `kv_*` block syntax), extend the compiler — do not edit
generated RTL manually.

## PnR blocker

`chipdb --test` FAILS on `xc7a200t.bin`. The likely cause is toolchain
mismatch: `.bba` generated on Linux, `bbasm` built on macOS. See
`evidence/CHIPDB_PNR_BLOCKER.md`. PnR is not retried until toolchain is
aligned and `chipdb --test` passes.
