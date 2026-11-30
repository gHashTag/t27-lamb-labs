# t27b — Gate-control layer for the open FPGA flow

`t27b` is a minimal hardware-control DSL layered on top of `.t27` specs. It
describes **managed primitives** — clock enable, reset, mux, register enable,
handshake, test mode — and lowers them through the same pipeline:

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
| L2 | Tiny B1 MAC / matvec PnR | NOT_STARTED |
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

## Minimal demo: `gate_control_demo`

`t27b/specs/gate_control_demo.t27` — an 8-bit counter with clock, reset, and
enable gating, driving an LED (MSB of counter).

Verification:

| Stage | Status | Evidence |
|---|---|---|
| `t27c check` | PASSED | 0 errors, 0 warnings |
| `t27c gen-verilog` | PASSED | 140 lines of synthesizable Verilog |
| Icarus conformance | PASSED | 8 / 8 vectors bit-exact vs golden model |
| Yosys `synth_xilinx` | PASSED | `rc=0`, 54 cells, est. LCs=10, check: 0 problems |
| PnR | NOT_STARTED | Blocked: chipdb integrity failure |

## Reproduce

```bash
# Typecheck
t27c check t27b/specs/gate_control_demo.t27

# Generate Verilog
t27c gen-verilog t27b/specs/gate_control_demo.t27 > /tmp/gcd.v

# Icarus conformance
iverilog -g2012 -o /tmp/tb_gcd t27b/tests/test_gate_control_demo.v /tmp/gcd.v
vvp /tmp/tb_gcd

# Yosys synthesis
yosys -p 'read_verilog -sv /tmp/gcd.v; synth_xilinx -top GateControlDemo'
```

## Rule

No hand-written Verilog. All datapath and control logic must be expressed in
`.t27` specs and lowered by `t27c`. If `t27c` cannot express a required
primitive, extend the compiler — do not edit generated RTL manually.
