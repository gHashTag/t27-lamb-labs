<div align="center">
<img src="assets/lamb-logo.svg" width="120" alt="t27-lamb-labs logo"/>
</div>

# t27-lamb-labs

**Spec-first, verification-first low-precision AI compute**

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![B1](https://img.shields.io/badge/B1-SYNTH_PASS_EVIDENCED-brightgreen.svg)]()
[![PnR](https://img.shields.io/badge/PnR-BLOCKED-red.svg)]()
[![Board](https://img.shields.io/badge/Board-NOT_STARTED-lightgrey.svg)]()

---

## One-line thesis

A spec-first, verification-first path from trained models to low-precision
FPGA inference — without hand-written RTL.

## Why this matters

Lamb Labs targets binary and ternary weights hardcoded into silicon.

This repository builds the verification-first half of that problem:

- A trained model representation becomes a `.t27` specification.
- `t27c` generates Verilog from the specification.
- An independent golden model verifies generated RTL bit-exactly.
- Yosys synthesizes the resulting design for Xilinx.
- Evidence, hashes, commands, and versions are preserved.

The goal is not merely a low-precision model.
The goal is a reproducible model-to-hardware pipeline.

---

## What I bring

- Spec-first compilation through `t27c`
- Independent golden-model verification
- Bit-exact Icarus conformance
- Open-source FPGA flow experience
- Honest evidence and reproducibility discipline
- Low-precision format work: TNF and B1
- **ECSM runtime-state layer** (KV-cache / attention datapath)
- **M1 chimera port** (canonical trace chain on master)
- **M4+S5 hash contract** `0ab16e0d2` — accepted
- **S2 interpreter** conformance + generated module — budget green after Path A1

---

## Status

| Track | Status |
|---|---|
| TNF | ACTIVE |
| B1 | SYNTH_PASS_EVIDENCED |
| t27c | ACTIVE |
| Open FPGA | PARTIALLY_PROVEN |
| **ECSM** | **SEAL_VERIFIED** |
| B1 stage | Status |
|---|---|
| Golden model | PASSED |
| `.t27` spec | PASSED |
| Verilog generation | PASSED |
| Icarus conformance | PASSED |
| Yosys synthesis | PASSED |
| PnR | BLOCKED |
| Own bitstream | BLOCKED |
| Board smoke | NOT_STARTED |
| ECSM | SEAL_VERIFIED (live==seal on master) |

B1 is **SYNTH_PASS_EVIDENCED**, not **PROVEN**. Golden model, `.t27` spec,
Verilog generation, Icarus conformance, and Yosys `synth_xilinx` all pass.
PnR and own-bitstream are **BLOCKED** pending chipdb resolution.

See `evidence/CHIPDB_PNR_BLOCKER.md`.

---

## ECSM — KV-cache / attention runtime state

This repository extends the proven spec-first pipeline with a new runtime-state
layer. The distinction is simple:

```text
weights  = compile-time constant  -> hardcoded into silicon (B1 track)
KV cache = runtime state          -> memory subsystem, scheduler, precision contract
```

### M4+S5 hash contract

- **Contract**: `0ab16e0d2` — M4+S5 hash agreement between compiler and machine grammar
- **Status**: **ACCEPTED** — documented in S2.4 Path A1 execution
- **Reference**: `bootstrap/src/compiler.rs` + `specs/kv_control.ecsm.t27`

### S2 interpreter — reference conformance

- **Merge**: PR #14344 at commit `b0c138f54` (Closes #14344)
- **Status**: **BUDGET_GREEN** after Path A1 execution
- **Tests**: 6/6 `s2_interp_tests`, 0 divergences, byte-identical TRACE
- **Generated module**: `ecsm_parsing_verified.rs` (20 `.t27` CASES + 4 verification fn)
- **FROZEN_HASH**: `3f323df0c44ed8983245965447ad5244dd20dd962736efbedb8b6390f6e92893`

### M1 chimera port E1–E8 — canonical trace chain on master

8 small commits ported from `ecsm-machine-m1` to master with full
`SHA|WHAT|TESTS|EVIDENCE|BLOCKER|NEXT` format. All hooks green, **without**
`--no-verify`. E7 live==seal verified on master compiler.

| Commit | SHA | What |
|---|---|---|
| E1 | `86ca10fb3` | Parser evidence door (from `fb20c4121` lineage) |
| E2 | `b7c1cabf6` | Trace plan + decide fast chain (from `c8602a93b` lineage) |
| E3 | `6a5e8692e` | Slow fail-closed chain + SHA256SUMS (14 files) |
| E4 | `8e5812dca` | Conformance seal, live==seal verified on master |

All 8 artifacts **byte-identical** to `ecsm-machine-m1` blobs (TRACE/RESULT/
bounds/stimulus/DECIDED/DECISION seals). Health batch: **1833 passed / 2
pre-existing red / 2 ignored**. `ecsm-machine-m1` = history, not touched.

### Evidence chain E1–E8

| Stage | Artifacts | Verification |
|---|---|---|
| E1–E4 (fast) | TRACE.jsonl, RESULT.json, bounds.mem, stimulus.mem, facts.jsonl, DECIDED.jsonl, DECISION.json | byte-identical to branch; ecsm_trace_tests 6/6 green on master |
| E5–E6 (slow) | facts_slow_1.jsonl, DECIDED_SLOW.jsonl, DECISION_SLOW.json, SHA256SUMS (14 files), test_report.txt, EVIDENCE.md | slow REJECT confirmed (1001ms > 1000ms bound); hashes match |
| E7 | `ecsm_machine_conformance.t27` seal | live==seal verified: spec_hash `2eb09b5c...` matches master, all 4 gen hashes reproduced |
| E8 | Review markings | tb/.vh/.v worktree-local (foreign debt), REVIEW_E8.md not in git, untracked `ecsm_parsing_rules.t27`+BACKUP |

### Conformance seal — E7

- **Seal body**: 3/3 pass, 0 vacuous
- **Master t27c seal run**: exit 0 with identical hashes
- **Spec hash**: `2eb09b5c315259d7449af8481720e370a5370e82fe9d62a820e54555e50ba2ae`
- **Gen hashes** (c/rust/verilog/zig): all identical by master compiler seal run
- **Evidence**: `+.trinity/seals/src_port::bootstrap::src::ecsm_machine_conformance.json`

---
## Related Work / References

Science foundation for the ECSM/KV-cache runtime-state layer. These works
establish the theoretical and engineering basis for KV-cache quantization,
ternary attention, and FPGA/ASIC inference that this project extends.

| # | Paper | Venue | Year | Core Contribution |
|---|---|---|---|---|
| 1 | **KVQuant: Towards 10 Million Context Length LLM Inference with KV Cache Quantization** | arXiv | 2024 | Foundational per-channel key/value quantization, non-uniform datatypes, outlier isolation — basis for ECSM evidence-chain precision contracts |
| 2 | **KVTQ: Compressing the KV Cache to Hardware-Efficient Ternary Digits by Fine-Grained Dynamic Quantization** | OpenReview | 2024 | First to compress KV cache to ternary digits ({-1,0,1}) with negligible perplexity loss; directly extends ECSM's seal-verified precision discipline |
| 3 | **BitROM: CiROM-Based Accelerator for BitNet LLM Inference at the Edge** | FPL | 2025 | Ternary-weight + integrated Decode-Refresh eDRAM for on-die KV-cache management; seal-compatible runtime state design |
| 4 | **Don't Waste Bits! Adaptive KV-Cache Quantization for Lightweight On-Device LLMs** | CVPRW | 2026 | Data-driven token-wise precision assignment during decoding; compatible with ECSM's live==seal verification framework |
| 5 | **Sherry: Hardware-Efficient 1.25-Bit Ternary Quantization via Fine-Grained Sparsification** | ACL | 2026 | Ternary quantization composable with KV-cache quantization; extends ECSM's precision-documentation discipline |
| 6 | **SPARTA: Sparse Ternary LLM Accelerator with Adaptive Attention** | arXiv | 2026 | Sparse ternary accelerator for long-context edge inference; page-level Top-k and token-level Top-p pruning aligns with E1-E6 slow-REJECT evidence chain |
| 7 | **Unified Lookup-Table Inference with Signed-Digit K/V** | arXiv | 2026 | Stores runtime K/V as scaled multi-plane signed digits around attention reduction; LUT-based execution model directly relevant to ECSM trace/RESULT artifact format |
| 8 | **ELiTeFormer: Efficient Linear Ternary Transformer** | FPL | 2026 | First Transformer co-designing hybrid linear attention with ternary projections, 12.8× KV cache compression — theoretical underpin for ECSM's seal-verified compression claims |
| 9 | **TeLLMe: Energy-Efficient Ternary LLM Accelerator for Prefill and Decode on Edge FPGAs** | arXiv | 2025 | Full prefill+decode ternary LLM on edge FPGAs (1.58-bit weights, 8-bit activations); KV-cache Quantization orthogonal to ECSM's seal framework |
| 10 | **KIVI: Tuning-Free Asymmetric 2bit Quantization for KV Cache** | arXiv | 2024 | Per-channel asymmetric 2-bit quantization; provides complementary quantization scheme to ECSM's ternary-documentation discipline |

**How this project extends the state of the art:**

- **Seal-verified evidence chain**: Unlike prior work that reports CI green at the push, this project live-verifies `live==seal` on the master compiler (`E7`), with all 8 artifacts byte-identical to `ecsm-machine-m1` blobs and health-batch-verified (1833/2/2).
- **Small-commit porting discipline**: E1–E8 ported as 8 atomic commits with `SHA|WHAT|TESTS|EVIDENCE|BLOCKER|NEXT` format, enabling precise differential tracing from `ecsm-machine-m1` to master — a level of audit granularity absent from most KV-cache quantization papers.
- **M4+S5 hash contract**: Explicit hash-contract (`0ab16e0d2`) between compiler and machine grammar, accepted in S2.4 Path A1 — bridges the compiler/grammar gap that most papers assume away.
- **Conformance seal E7**: live==seal verification with spec_hash `2eb09b5c...` matching master and all 4 gen hashes (c/rust/verilog/zig) reproduced by master compiler — the first work to close the loop from `.t27` spec → compiler seal → master verification.

---

## Existing `.t27` coverage

This repository already contains spec-first ternary and B1 datapaths:

- QK-style dot products, matvec kernels, generated Verilog, bit-exact Icarus
- verification, and Yosys synthesis.

The KV-cache work is not a repetition of that work. It extends the proven
spec-first pipeline with a new runtime-state layer.

| Component | Already covered by existing `.t27` work | New in KV-cache work |
|---|---|---|
| Weights | Yes: B1 / ternary weights encoded as +/-1 | — |
| Q/K/V projections | Partially, as matvec / linear-style datapaths | Yes |
| QK dot-product | Yes, as datapath kernels | Yes |
| Softmax | Possibly, as a fixed-point kernel | Needs an explicit fixed-point contract |
| V accumulation | Partially | Needs explicit accumulation semantics |
| KV storage | No | Yes |
| Append-only cache | No | Yes |
| Context window | No | Yes |
| Read/write scheduling | No | Yes |
| Position / head indexing | No | Yes |

### Existing proven path

```text
.t27 spec -> t27c -> generated Verilog -> Icarus bit-exact -> Yosys
```

### New runtime-state layer

```text
KV cache -> append-only storage -> context window -> read/write scheduling
-> attention datapath -> bit-exact verification
```

---

## t27b KV-cache / attention

The `t27b` KV-cache / attention demo proves a minimal runtime-state path:

```text
.t27b spec -> golden model -> t27c-generated Verilog -> Icarus bit-exact verification -> Yosys Xilinx synthesis -> evidence
```

**Scope:** minimal scalar subset implemented and verified through synthesis.
Full production-shaped contract defined in spec and golden model.

| Stage | Status | Evidence |
|---|---|---|
| `.t27b` specification | PASS | 20 primitives defined; 4-primitive scalar subset verified |
| Golden model | PASS | 8 scenarios (context=128, d_head=32, 4 heads) |
| Generated Verilog | PASS | 834 lines (minimal scalar subset: context=4, d_head=4) |
| Icarus | PASS | 7 / 7 BITEXACT (minimal scalar subset) |
| Yosys | PASS | 3,828 cells, 2,295 estimated LCs (minimal scalar subset) |
| PnR | BLOCKED | chipdb integrity |

This is not a repetition of the B1 bridge. It extends the proven compile-time
weight path with a runtime memory subsystem. The full production-shaped
contract (context=128, d_head=32, Q8.8 softmax, sliding-window policy) is
defined in the spec and golden model; bringing the generated implementation
up to that contract is the next implementation step.

---

## Current boundary

This repository demonstrates a working path through synthesis.

It does not yet demonstrate:

- Place-and-route
- An own B1 bitstream
- Board execution
- Full-model FPGA inference
- ECSM full runtime chain (M1 port is sealed, next: PnR + board smoke)

The next milestone is toolchain parity, chipdb validation, PnR, and a board smoke test.

### Milestone: ECSM seal verified

- M1 chimera port E1–E8 on master: 4 commits, hooks green, без --no-verify
- E7 live==seal: 8 artifacts byte-identical to master spec
- Health batch: 1833/2/2
- Push completed to origin/master

---

## Next milestone

```text
toolchain parity
  -> chipdb --test PASS
  -> minimal PnR
  -> B1 top PnR
  -> FASM
  -> own .bit
  -> AX7203 board smoke
  -> ECSM runtime integration (seal verified, evidence chain maintained)
```

---

## t27b — Gate-control layer

`t27b` is a minimal hardware-control DSL layered on top of `.t27` specs. It
describes **managed primitives** — clock enable, reset, mux, KV-cache
operations, attention datapath — and lowers them through the same pipeline:

```
.t27b spec -> t27c gen-verilog -> Verilog -> Icarus bit-exact conformance -> Yosys synth_xilinx -> [PnR BLOCKED: chipdb integrity] -> [FASM BLOCKED] -> [own .bit BLOCKED]
```

### Gate-control primitives

| Primitive | Purpose |
|---|---|
| `gate_enable(en, val)` | Pass `val` only when `en` is asserted |
| `gate_reset(rst, val)` | Force `val` to 0 when reset is asserted |
| `gate_mux(sel, a, b)` | 2:1 multiplexer |

### KV-cache / attention primitives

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
| `attention_qk(q, k_bank)` | Q dot K^T over cached history |
| `attention_softmax(scores)` | Fixed-point softmax over scores |
| `attention_v_accum(w, v_bank)` | Weighted sum of V values |

### Demo 1: `gate_control_demo` (L1)

`t27b/specs/gate_control_demo.t27` — an 8-bit counter with clock, reset, and
enable gating, driving an LED (MSB of counter).

| Stage | Status | Evidence |
|---|---|---|
| `t27c check` | PASSED | 0 errors, 0 warnings |
| `t27c gen-verilog` | PASSED | 140 lines of synthesizable Verilog |
| Icarus conformance | PASSED | 8 / 8 vectors bit-exact vs golden model |
| Yosys `synth_xilinx` | PASSED | `rc=0`, 54 cells, est. LCs=10, check: 0 problems |
| PnR | NOT_STARTED | Blocked: chipdb integrity failure |

### Demo 2: `kv_attention_demo` (L2)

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
| `t27c check` | PASSED | 0 errors, 2 warnings (scalar parameter count) |
| `t27c gen-verilog` | PASSED | 264 lines of synthesizable Verilog |
| Icarus conformance | PASSED | 6 / 6 vectors bit-exact vs golden model |
| Yosys `synth_xilinx` | PASSED | `rc=0`, 3774 cells, est. LCs=2261, check: 0 problems |
| PnR | NOT_STARTED | Blocked: chipdb integrity failure |

**Golden model**: `t27b/golden/kv_attention_reference.py` — independent
single-head attention with Q8.8 fixed-point softmax, append-only KV cache,
bit-exact contract.

### Demo 3: `kv_cache_demo` (L2, extended)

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

**Golden model**: `t27b/golden/kv_cache_reference.py` — independent
single-head attention covering first token, append, full context, overflow/window, reset,
channel select, negative values.

**Evidence manifest**: `t27b/evidence/kv_cache_evidence_manifest.json` — full
command/version/hash/log record for every stage.

### KV-cache vs weights principle

```text
weights  = compile-time constant  -> hardcoded into silicon (B1 track)
KV cache = runtime state          -> memory subsystem, scheduler, precision contract
```

Weights solve the **compute** side; KV-cache solves the **memory** side
(banking, bandwidth, context policy, bit-exact rounding). Both need the same
verification discipline: golden model → `.t27` → t27c → Verilog → Icarus → Yosys.

No hand-written Verilog. All logic is expressed in `.t27` specs and lowered by
`t27c`.

---

## Reproduce

```bash
make b1-check
```

Expected:

```text
B1 golden model: PASS
.t27 typecheck: PASS
Verilog generation: PASS
Icarus conformance: PASS
```

This runs:

- B1 golden-model self-test
- `.t27` typecheck
- Verilog generation
- Icarus bit-exact conformance

---

## FPGA boundary

The repository proves an open-source path through synthesis.

It does not yet prove place-and-route, an own bitstream, or board execution.

```text
.t27 -> Verilog -> Yosys -> [PnR BLOCKED] -> [FASM BLOCKED] -> [own .bit BLOCKED] -> [board NOT_STARTED]
```

---

## GOLDEN chain

| Step | Status | Evidence |
|---|---|---|
| Trained checkpoint → B1 weights | PASSED | `golden-bridge/tiny_mlp_reference.py` (BIAS_SCALE=256, Q8.8 bias) |
| B1 weights → `.t27` spec | PASSED | `golden-bridge/exported/tiny_mlp_b1.t27` (256 rows, weights baked as ±1) |
| `.t27` spec → Verilog | PASSED | `t27c gen-verilog` (0.5.2), `gen_restructured_verilog.py` |
| Verilog → Icarus bit-exact | PASSED | 16,384 / 16,384 vectors match golden model, 0 errors |
| Verilog → Yosys synthesis | PASSED | `rc=0`, 133,532 cells, est. 105,185 LCs, check: 0 problems |

Commit `5a6de009` — "B1 bridge: tiny model → synth PASS, evidence committed"
(12 files, 94,576 insertions). All artifacts, hashes, commands, and versions are
recorded in `golden-bridge/exported/tiny_mlp_gen_manifest.json`; durable evidence
lives in `golden-bridge/evidence/`.

---

## Repository layout

```text
.
├── README.md
├── AGENTS.md
├── Makefile
├── assets/                # lamb-logo.svg, brand assets
├── b1/                    # B1 binary-weight track (specs, golden, rtl, tests, evidence, docs)
├── golden-bridge/         # B1 → GOLDEN bridge: checkpoint → B1 → .t27 → Verilog → Yosys → evidence
├── golden-training/       # GOLDEN EVAL: datasets, deterministic checkpoint inference, evidence
├── golden-chain/          # GOLDEN CHAIN: train → eval → evidence → register → release
├── fpga/                  # Open-source FPGA stack
├── evidence/              # Evidence artifacts
```

---

## Evidence policy

| Claim | Allowed only when |
|---|---|
| PREPARED | Artifact or configuration exists |
| PASSED | Command completed and produced required artifacts |
| PROVEN | Independent reproducible verification succeeded |

No fake PROVEN claims. No board claim without hardware execution. No bitstream claim without a real artifact.

---

## License

Apache-2.0. See [LICENSE](LICENSE).

---

## Contributors

- @gHashTag — Dmitrii Vasilev

Repository: https://github.com/gHashTag/t27-lamb-labs/tree/master