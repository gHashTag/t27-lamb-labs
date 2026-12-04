# B-ESTIMATE via open toolchain (Yosys + nextpnr-xilinx + iverilog/verilator) — 2026-12-03

## Status and label

**ESTIMATE.** Every number below is a tool output of an open-source synthesis /
place-and-route / simulation run performed on `w3070` (Windows 11 + WSL2 Ubuntu,
user `t27ssh`) on 2026-12-03 ~00:20–02:45 +07. Nothing in this directory is a
board measurement, a Vivado number, or a routed-on-AX7203 claim. Gate C
(routed build → bitstream → board load) was NOT executed and remains a separate
gate. Per D5 the hardware lane stays HOLD.

This run supersedes the cancelled Vivado/AMD plan (owner decision
`DECISION: STOP_VIVADO_PATH`, `RULE: OPEN_TOOLCHAIN_ONLY`,
`NO_AMD_INSTALLER: ENFORCED`, `NO_OWNER_DOWNLOAD: REQUIRED`, 2026-12-02).
No AMD installer was downloaded or run; no Vivado install is required.

## Subject (chain of custody — no substitution)

The B-ESTIMATE subject is the **shipped-bitstream demo design**, recovered
byte-exact from git history of the T1 lineage:

| File | sha256 | Source |
|---|---|---|
| `ternary_mac_synth.v` | `c6d50bb1f710ecadc5805431f6b23b711416fe50aef2498eb37b2dc600ad0b52` | `git show a950ac2:evidence/codesign/ternary_mac_synth.v` (= R8 record `evidence/recovery_demo_top/recovery_2026-11-23.log`, commit `50d633fb`) |
| `ternary_mac_demo_top.v` | `e2614d3d4f1c422c75e6f2f61e6b74846bf1f65b3a980826c3cbb00272cdf4e3` | `git show a950ac2:rtl/ternary_mac_demo_top.v` |
| `ternary_mac_demo_top.xdc` | `c7c8433a0b34981f0a75db59fe90c6a8d44f0de0cddb7293cd4509b75f6cd142` | `git show 50d633fb:rtl/ternary_mac_demo_top.xdc` |
| `tb_ternary_mac.v` | `b32192e67d33b665d03b2d33b4e6b68f7ee9d4b9168ff101bf22decadb251564` | new self-checking testbench (this run) |

The committed `rtl/ternary_mac_demo_top.v` instantiates `ternary_mac_top`,
which is absent from the `rtl/` tree at `a950ac2`; the recovery source above is
the only Verilog in the whole history carrying that module
(`git log --all -S "module ternary_mac_top" -- '*.v'` → exactly `acef7c53`),
and it is byte-identical to the file that produced the shipped bitstream per
the R8 recovery log.

## Tools (all pre-existing on w3070; nothing was installed)

| Tool | Version (verbatim banner) | Path on w3070 |
|---|---|---|
| Yosys | `Yosys 0.71+140 (git sha1 0aea618d4, Release, Clang /usr/bin/clang++ 21.1.8)` | `~/oss-cad-suite/bin/yosys` |
| nextpnr-xilinx | native ELF build, banner `"nextpnr-xilinx" -- Next Generation Place and Route (Version )` | `~/nextpnr-xilinx-build/nextpnr-xilinx` |
| Icarus Verilog | `Icarus Verilog version 14.0 (devel) (s20260301-1296-ga2f4a3ac1-dirty)` | `~/oss-cad-suite/bin/iverilog` |
| Verilator | `Verilator 5.055 devel rev v5.054-432-g664f8840e (mod)` | `~/oss-cad-suite/bin/verilator` |
| chipdb XC7A200T | 333,207,792 B, md5 `59f828c441e6e6081bfee63ff994660e` (= SSOT-verified value in `evidence/ax7203_build/ax7203_build_report.json`) | `~/t27os/fpga/xc7a200tfbg484-2.bin` |

## 1. Synthesis (Yosys) — MEASURED tool output, ESTIMATE class

Command (working dir `~/b_estimate_open/`):

```
~/oss-cad-suite/bin/yosys -l synth.log -p \
  "read_verilog -sv ternary_mac_synth.v ternary_mac_demo_top.v; \
   synth_xilinx -family xc7 -nodsp -nosrl -top ternary_mac_demo_top -flatten; \
   stat -hierarchy; write_json ternary_demo.json"
```

- `yosys` exit 0; `CHECK pass … Found and reported 0 problems`;
  `Estimated number of LCs: 10`; `ternary_demo.json` = 13,896,364 B.
- **34 cells** = 1 `$scopeinfo` + 1 `BUFG` + 1 `CARRY4` + 6 `FDRE` + 4 `INV`
  + 19 `LUT1` + 2 `OBUF` — **cell histogram exactly matches** the shipped
  bitstream reference (`a950ac2:evidence/utilization/shipped_bitstream_stat.txt`,
  produced with Yosys 0.67+post on the bench Mac).
- Honest caveat: wire accounting differs across Yosys versions (this run:
  37 wires / 45 wire bits / 24 public wires / 32 public wire bits vs the R8
  0.67 run: 46 / 252 / 40 / 180). Cell-level identity is exact; the wire-count
  difference is a version-reporting difference, not a re-proof of structural
  identity (that proof stands for the 0.67 run in the R8 log).

## 2. Place & route (nextpnr-xilinx) — MEASURED tool output, ESTIMATE class

Two failed attempts first (both kept as evidence):

- With committed XDC → exit 255: `ERROR: Unable to constrain IO 'led_r23',
  device does not have a pin named 'R23'` (`pnr.log`). **Finding: the committed
  XDC pins R23/T23 belong to QMTech Wukong V1 / XC7A100T-FGG676 and do not
  exist on the XC7A200T target.**
- Without XDC → exit 255: `ERROR: port led_r23 of type PAD has no IOSTANDARD
  property` (`pnr_noxdc.log`).

Successful run used a declared **AX7203 pin substitution** (`ternary_demo_ax7203.xdc`):
LED pins **B13 / C13 (LVCMOS33)** taken verbatim from committed AX7203 evidence
`a950ac2:evidence/ax7203_build/ax7203_attn.xdc` (there `led0`/`led1`), mapped to
the demo's `led_r23`/`led_t23` ports. This is a pin-mapping substitution for the
board-equivalent device, not a reproduction of the original Wukong V1 pinout.

```
timeout 900 ~/nextpnr-xilinx-build/nextpnr-xilinx \
  --chipdb ~/t27os/fpga/xc7a200tfbg484-2.bin \
  --json ternary_demo.json \
  --xdc ternary_demo_ax7203.xdc \
  --write ternary_demo_routed.config \
  --report pnr_report.json \
  --freq 50 --seed 1 > pnr_ax7203.log 2>&1
```

- **exit 0.** Device utilisation: `SLICE_LUTX 31/269200 (0%)`,
  `SLICE_FFX 6`, `CARRY4 1/33650`, `PAD 2/1062`, `IOB33_OUTBUF 2`,
  `BUFGCTRL 1/32`, DSP48E1 0, BRAM 0. Routed design written
  (`ternary_demo_routed.config`, 81,113 B) + `pnr_report.json`.
- Timing: `Info: Max frequency for clock 'chain[19]': 751.88 MHz (PASS at
  50.00 MHz)` pre-route; `829.88 MHz (PASS at 50.00 MHz)` post-route.
  **Honest caveat:** `'chain[19]'` is the ring-oscillator net; the netlist
  carries 21 combinational loops (the oscillator, by design) which nextpnr
  **ignores** in timing analysis (`Warning: timing analysis: 21 combinational
  loop(s) present…`). The MHz figure is a loop-delay estimate for the
  oscillator net, **not** a functional-clock Fmax and **not** a board
  measurement. Also notable: the CARRY4 carry chain **did route** on this
  run — the earlier openXC7 carry-chain routing blocker did not reproduce on
  this design/flow combination.

## 3. Simulation (iverilog 14.0) — MEASURED

```
~/oss-cad-suite/bin/iverilog -g2012 -o sim_mac.vvp tb_ternary_mac.v ternary_mac_synth.v
~/oss-cad-suite/bin/vvp sim_mac.vvp
```

- Compile exit 0, 6/6 checks PASS (`PASS expect=… got=…` ×6),
  `SIM_RESULT: ALL_TESTS_PASSED`, `$finish called at 66000 (1ps)`.
  Covered: `w_code=01 → +a`, `10 → −a`, `00/11 → 0` (decode), 32-bit
  sign-extension of the 9-bit product, hold on `en=0`.
- Verilator `--lint-only -Wall`: 3 style warnings (DECLFILENAME, TIMESCALEMOD,
  PROCASSINIT), **0 functional errors** (`verilator_lint.txt`).

## Artifact inventory (w3070 `~/b_estimate_open/`)

sha256 as recorded during the run (2026-12-03 01:1x–02:45 +07):

```
c6d50bb1f710ecadc5805431f6b23b711416fe50aef2498eb37b2dc600ad0b52  ternary_mac_synth.v
e2614d3d4f1c422c75e6f2f61e6b74846bf1f65b3a980826c3cbb00272cdf4e3  ternary_mac_demo_top.v
c7c8433a0b34981f0a75db59fe90c6a8d44f0de0cddb7293cd4509b75f6cd142  ternary_mac_demo_top.xdc
bbea1a62f94fa4296061974c3957488ceb66f4a6286389e21ee03a91beec76f9  ternary_demo_ax7203.xdc
7ec642bc5dc970b64e372c9b4da9f887cfc691fd5ff49bac66d7454a6a88edab  synth.log
83400a72b5f0df4e5f59a70affc2ba273dcfd1cfadad9dad1222dd225ecd4183  ternary_demo.json (13,896,364 B; committed here gzipped)
f52cd03900eba3615f63aff268ad27d9f7df3b3605744ea28313b1b64f8101b4  pnr_ax7203.log
5e910a357a8ffed17e769ae300483a68dc7ab5277028eb6a79d5a33ff6572ae0  pnr_report.json
7436bfe859a487a89d330e652e1bf400aae6c967cdcadbaf580fa4d592c321e9  ternary_demo_routed.config
b32192e67d33b665d03b2d33b4e6b68f7ee9d4b9168ff101bf22decadb251564  tb_ternary_mac.v
b849801bda92d622ebe2012a8e70b6c32cdc0f73931e6af3d09d8b5c6ce8dc61  sim_out.txt
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  iverilog_err.txt (empty)
e94759c8150a65746e1e9a61db603fafbac3f63da232adf4fcfbbc86b3de4372  verilator_lint.txt
900914d161e1985872d4765c5973798b2be8e17019d956915d0e2947d050d61f  sim_mac.vvp
```

Note: `ternary_demo.json` is committed gzipped (`ternary_demo.json.gz`) to keep
the tree light; the sha256 above is the **uncompressed** original recorded on
w3070 during the run.

## Acceptance fields

```
B_ESTIMATE_TOOLCHAIN: OPEN_SOURCE
SYNTH: YOSYS
PNR: NEXTPNR
SIM: IVERILOG_OR_VERILATOR
VIVADO: NOT_REQUIRED
AMD_INSTALLER: CANCELLED
EVIDENCE: VERSIONS_STATS_AND_HASHES_RECORDED
```

---

# Gate C addendum — routed build + bitstream produced (2026-12-04)

**Supersession.** The intro above says Gate C "was NOT executed". That sentence
is now withdrawn in writing and replaced by this addendum: the **routed build +
bitstream generation leg of Gate C was executed on 2026-12-04** (owner GO
`DECISION: GO_GATE_C_AND_EVIDENCE_COMMIT`, `EVIDENCE_COMMIT: BACKUP_LINE_ONLY`,
and the server-build autopilot GO `DECISION: GO_SERVER_BUILD_AUTOPILOT`). The
**board load leg is still NOT executed** — it is owner-gated
(`DECISION_JTAG: WAIT_FOR_OWNER_HARDWARE`; AX7203 + Digilent HS2 not connected
to the bench Mac). Per D5 the hardware lane stays HOLD; nothing here is a board
claim.

## Gate C chain (all steps on w3070, `~/b_estimate_open/`, nohup, 50 s wall)

Every tool was already on the box; nothing was installed. The exact commands
are recorded in `gatec2/chain.log`; the driver script mirror is this sequence:

1. **Yosys** — the archived recipe from `synth.log`:
   `read_verilog -sv ternary_mac_synth.v ternary_mac_demo_top.v; synth_xilinx -family xc7 -nodsp -nosrl -top ternary_mac_demo_top -flatten; stat -hierarchy; write_json ternary_demo_gatec.json`
   → exit 0, `ternary_demo_gatec.json` = 13,896,364 B,
   sha256 `83400a72b5f0df4e5f59a70affc2ba273dcfd1cfadad9dad1222dd225ecd4183` —
   **byte-identical to the archived 2026-12-03 `ternary_demo.json`**
   (deterministic synthesis confirmed).
2. **nextpnr-xilinx** (`~/nextpnr-xilinx-build/nextpnr-xilinx`, native ELF;
   `--help` lists `--fasm arg`) with chipdb
   `~/t27os/fpga/xc7a200tfbg484-2.bin` (md5 `59f828c441e6e6081bfee63ff994660e`,
   SSOT-verified) and the AX7203 XDC (`ternary_demo_ax7203.xdc`, declared
   pin substitution led_r23→B13, led_t23→C13, owner-approved
   `AX7203_PIN_VARIANT`):
   `--json ternary_demo_gatec.json --xdc ternary_demo_ax7203.xdc --write ternary_demo_routed_gatec.json --report gatec2/pnr_report3.json --freq 50 --fasm ternary_demo.fasm`
   → exit 0, `ternary_demo.fasm` = 378 lines / 15,651 B, 21 warnings / 0 errors.
   The 21 warnings are the same abc9 combinational-loop set as the archived
   run (benign for the bitstream, disclosed). Placement checksum
   `Info: Checksum: 0x0ccdd0e4` **matches the archived run**; post-route
   checksum `0x7e4d4a53` (fresh route, new run). Ports constrained:
   `led_r23 → IOB_X0Y233`, `led_t23 → IOB_X0Y234` (= B13/C13 package pins).
3. **fasm2frames** (`~/prjxray-src/utils/fasm2frames.py` under
   `~/prjxray_venv/bin/python`, `PYTHONPATH=~/prjxray-src`,
   `XRAY_ALLOW_MISSING_FEATURES=1`,
   `--db-root ~/prjxray/database/artix7 --part xc7a200tfbg484-2`) → exit 0,
   20,230 lines / **22,698,060 B — exactly the size of the Nov-22 flow's
   `cf.frames`** (same part class, complete frame file). The Antlr4→textX
   parser-fallback ImportError line in `gatec2/f2f.log` is a known benign
   warning (slow pure-Python parser used).
4. **xc7frames2bit** (`~/.local/bin/xc7frames2bit`,
   `--part_file ~/prjxray/database/artix7/xc7a200tfbg484-2/part.yaml --part_name xc7a200tfbg484-2 --frm_file ternary_demo.frames --output_file ternary_demo_ax7203.bit`)
   → exit 0, **`ternary_demo_ax7203.bit` = 9,730,763 B**.

## Gate C artifacts (fetched to Mac 2026-12-04 ~22:0x +07; sha256 verified)

```
6969fddc638a1299f74f0c29954e6e8f0eb51423274d495481ee4dfb1f4f62b2  gatec2/ternary_demo_ax7203.bit  (9,730,763 B)
fb267236f37b862fde536b8b4e86683337a3b5ffdd36b17f9a3bf848dd85e141  gatec2/ternary_demo.fasm        (15,651 B)
15901725b18cde1938fcc751f64ae05c151cd08a3ae113026c7af387d6d81ec2  gatec2/ternary_demo.frames      (22,698,060 B)
dd94b00fc02cc2f706b9f72bfde1e20b9ef5c0dbd81d3ff31502efc0ed1b6b39  gatec2/pnr3.log
6ee66a6f5be26992b834677de912a5e4f46f4074a63abf4073a5bd7a0f2c4c57  gatec2/chain.log (final; see note)
```

Note on `chain.log`: the server-side script hashed `chain.log` mid-run, before
appending its final `GATE_C3_STATUS` lines, so the hash it printed for itself
(`4f76e53d…`) refers to a shorter prefix. The local file above is the final
version. The four actual artifacts (bit, fasm, frames, pnr3.log) match the
server-side hashes exactly. `ternary_demo.frames` is stored here gzipped
(`ternary_demo.frames.gz`) — the sha above is the uncompressed original.

## Timing — loop-delay estimate only (per-run)

Post-route static timing: `Max frequency for clock 'chain[19]': 626.96 MHz
(PASS at 50.00 MHz)`. This is the same **loop-delay estimate class** as the
archived 829.88 MHz: it characterises the ring-oscillator LUT chain inside
`chain[19]` under this particular route, not a functional clock rate of any
design domain. Two runs produce different numbers (829.88 vs 626.96) — that is
expected route variance, and it is exactly why the number must never be quoted
as an Fmax.

```
FMAX_CLAIM: FORBIDDEN
GATE_C: ROUTED_BUILD_BITSTREAM (bitstream leg DONE; board load pending owner)
BOARD: NOT_OBSERVED (owner-gated: HS2 + AX7203 not connected)
BITSTREAM: HASH_RECORDED
MASTER: UNTOUCHED (master cdf7b14c; T1 backup origin/backup/presale-20261129 untouched)
EVIDENCE: COMMITTED_TO_BACKUP_LINE (this branch)
```

## Gate C acceptance fields

```
GATE_C_BITSTREAM: PRODUCED (open toolchain only; no Vivado, no AMD installer)
GATE_C_TARGET: AX7203_PIN_VARIANT_ONLY
GATE_C_PROGRAMMING: OWNER_GATED_HS2 (openFPGALoader 1.1.1 on Mac, ready; ftdi -3 until board connected)
NO_DEPLOY_WITHOUT_OWNER: ENFORCED
```
