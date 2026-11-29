# t27-lamb-labs

**t27-lamb-labs** is the Trinity-S-AI-DNA lab repository for **t27 / t27b** workflows: spec-first ternary language compilation, open-source FPGA synthesis, conformance testing, evidence, and developer experience.

The project separates three concerns:

1. **`.t27` compiler (`t27c`)** — spec → Verilog / Zig / C codegen, bit-exact, with invariant laws (L0–L7).
2. **B1 binary-weight track** — binary weights `{-1, +1}` hardcoded into silicon, aligned with Lamb Labs' hardcoded-AI-model thesis.
3. **Open-source FPGA pipeline** — Vivado-free flow: `.t27` → Verilog → yosys → nextpnr-xilinx → prjxray/fasm2frames → xc7frames2bit → `.bit`, targeting Artix-7 XC7A200T (AX7203).

Published artifacts: **Golden Ruler** numeric-format catalog with bit-exact conformance packs (FP8/BF16/MXFP4/Microscaling, incl. TNF ladder) — [arXiv:2606.09686](https://arxiv.org/abs/2606.09686), cross-validated against ml_dtypes 0.5.4.

## Tracks

| Track | Purpose | Status |
|---|---|---|
| TNF | Ternary network format and datapaths | ACTIVE |
| B1 | Binary-weight datapaths | SIMULATION_READY |
| t27c | `.t27` compiler | ACTIVE |
| Open FPGA | Yosys / nextpnr-xilinx / bitstream tooling | PARTIALLY_PROVEN |
| IGLA coder | Trained codegen checkpoint + honest 30-task A/B eval | EVAL_MEASURED (1/30 full_pass) |

B1 is **SIMULATION_READY**, not **PROVEN**. Golden model, `.t27` spec, Verilog generation, and Icarus conformance pass bit-exact. PnR and own-bitstream are **BLOCKED** pending chipdb resolution. See `evidence/CHIPDB_PNR_BLOCKER.md`.

## Reproduce B1

```bash
make b1-check
```

This runs:

- B1 golden-model self-test
- `.t27` typecheck
- Verilog generation
- Icarus bit-exact conformance

Expected: all stages PASS.

## Trained model: IGLA coder (honest A/B eval)

A small trained code-generation checkpoint exists and is measured on the frozen 30-task bank (`TASKS_VERSION=1`, pinned at master `6a6bc3fc`). This is **not** a Lamb-Labs-scale 1-bit LLM — it is a small checkpoint with an honest measurement and a clear improvement program.

| Artifact | Value |
|---|---|
| Checkpoint | `igla-coder-v8-gpu.pt` (GPU-trained) |
| SHA-256 | `8c49b4eaa63e77045be9cd85779f47dd56a4e7e4d58ce023d657bd668d00e1d9` |
| Dataset | corpus-v8: 721 real + 1,676 synth = 2,397 pairs (synth v4: kept 1,676 / rejected 4) |
| Eval bank | 30 tasks × 2 arms (baseline greedy vs stop-close), per-task evidence + raw compiler logs |

### Measured results

| Arm | full_pass | Verdict breakdown |
|---|---|---|
| Baseline (greedy, 512B) | **0 / 30** | 30 BLOCKED (parse-breaking trailing junk) |
| Stop-close | **1 / 30** | 1 PASS, 5 FAIL (semantic), 24 BLOCKED (structure) |

Diagnosis: the checkpoint is not degenerate and emits correct bodies; failures are **structural** (unbalanced blocks, trailing junk, no EOS supervision) rather than semantic capacity. Full corpus expansion alone did not improve full_pass.

### Next levers (P0)

1. Grammar/template-constrained decoding (removes the 24 structural BLOCKED)
2. Corpus-v9: EOS after final brace + post-EOS masking + multi-line if/else synth families (built, awaiting retrain)
3. Structural eval metrics: `parse_valid`, `compile_ok`, `semantic_pass`, `eos_hit`, `trailing_junk`
4. B1 quantizer + weight exporter — first real checkpoint → B1 → RTL bridge

Evidence lives in the t27 anchor worktree under `build/anchor/igla-v1/` (`gpu-eval-v8-{base,stopclose}/logs/score-30.json`, `t27c-raw/`, corpus manifests).

## Open-source FPGA pipeline (Vivado-free)

Target device: **Artix-7 XC7A200T-2** (ALINX AX7203, FBG484 package).

### Flow

```
.t27 spec → t27c gen-verilog → Verilog → yosys synth_xilinx → netlist → nextpnr-xilinx → FASM → prjxray fasm2frames → frames → xc7frames2bit → .bit
```

### Verified

| Stage | Status |
|---|---|
| `.t27` compilation | PASSED |
| Verilog generation | PASSED |
| Icarus conformance | PASSED |
| Yosys synthesis | PASSED |
| ChipDB integrity | BLOCKED |
| nextpnr-xilinx PnR | BLOCKED |
| FASM | BLOCKED |
| Own `.bit` | BLOCKED |
| Board smoke | NOT_STARTED |

- `.bit` generated without Vivado: `bitstream/ternary_mac_demo_top_200t_xc7a200tfbg484-2.bit` (9,730,764 bytes) — tooling evidence only, not B1 PnR output
- `make fpga-open-all` exits 0
- Conformance: PASS (263/263)

## Evidence policy

| Claim | Allowed only when |
|---|---|
| PREPARED | The script, configuration, or documentation exists |
| PASSED | The command completed successfully and produced required artifacts |
| PROVEN | Independent reproducible verification succeeded |

No fake PROVEN claims. No bitstream claim without real artifact.

## Repository layout

```
.
├── README.md
├── AGENTS.md
├── Makefile
├── b1/                    # B1 binary-weight track (specs, golden, rtl, tests, evidence, docs)
├── golden-training/       # GOLDEN EVAL: datasets, deterministic checkpoint inference, evidence
├── golden-chain/          # GOLDEN CHAIN: train → eval → evidence → register → release
├── fpga/                  # Open-source FPGA stack
├── bitstream/             # .bit artifacts
├── evidence/              # Evidence artifacts
├── scripts/               # regress_all.sh, fpga_open_all.sh, manifest.py
└── skills/                # Extracted executable skills
```

## Milestones (honest statuses)

| # | Milestone | Status |
|---|---|---|
| M0 | Lab foundation | DONE |
| M1 | Ternary numeric core | CORE_COMPLETE / COVERAGE_COMPLETE |
| M2 | Bit-exact hardware pipeline | PIPELINE_OPERATIONAL |
| M3 | FPGA implementation | OPEN_SOURCE_BITSTREAM_PROVEN / PNR_FROM_OWN_FLOW_PENDING |
| M4 | Tapeout readiness | NOT_STARTED |
| M5 | Silicon-facing release | NOT_STARTED |

## License

Apache-2.0. See [LICENSE](LICENSE).

## Contributors

- @gHashTag — Dmitrii Vasilev

## B1 → GOLDEN bridge plan

Connects the trained checkpoint to the B1 FPGA path:

```text
GOLDEN checkpoint
  → B1 quantization (weights {-1, +1})
  → B1 weight export
  → .t27 spec
  → t27c gen-verilog
  → Icarus bit-exact conformance
  → Yosys synthesis
  → PnR [BLOCKED]
  → own .bit [BLOCKED]
  → board smoke [NOT_STARTED]
```

| Step | Status | Evidence |
|---|---|---|
| Trained checkpoint → B1 weights | NOT_STARTED | Checkpoint exists (sha256 `8c49b4ea…`); no quantization code yet |
| B1 weights → .t27 spec | NOT_STARTED | No export code yet |
| .t27 spec → Verilog | NOT_STARTED | Awaits .t27 array/loop lowering |
| Verilog → Icarus bit-exact | NOT_STARTED | Awaits generated RTL |
| Verilog → Yosys synthesis | NOT_STARTED | Awaits generated RTL |
| Synthesis → PnR | BLOCKED | ChipDB integrity failure |
| PnR → own .bit | BLOCKED | PnR cannot complete |
| Own .bit → board smoke | NOT_STARTED | No hardware access |

## Lamb Labs demo path

What Niki can see in 2 minutes:

```text
tiny model
  → B1 quantization
  → .t27 spec
  → t27c gen-verilog
  → Icarus bit-exact conformance
  → Yosys synthesis [PASSED]
  → PnR [BLOCKED: chipdb integrity]
  → own .bit [BLOCKED]
  → board smoke [NOT_STARTED]
```

Run `make b1-check` to reproduce the simulation layer end-to-end.
