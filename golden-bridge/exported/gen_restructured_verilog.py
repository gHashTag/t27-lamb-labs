#!/usr/bin/env python3
"""
Generate Yosys-safe Verilog for TinyMLPB1 (256 output rows).

Structure (avoids the Yosys PROC_DLATCH segfault on a giant on_comb):
  - abyte, h0..h31        : copied verbatim from t27c output (Icarus-verified)
  - row0..row255          : one small function per output row (same arithmetic
                            as the .t27 spec that passed Icarus 2048/2048)
  - 32 always_comb blocks : h_j_out = h_j(x0..x5)
  - 256 always_comb blocks: row_k_out = row_k(h0_out..h31_out)
  - flat priority mux     : result = sel==0 ? row_0_out : ... : row_255_out

Every process is tiny; no monolithic on_comb function remains.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tiny_mlp_reference import load_b1  # noqa: E402

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_VERILOG = os.path.join(SCRIPT_DIR, "tiny_mlp_b1.v")            # t27c output (for h_j / abyte bodies)
DST_VERILOG = os.path.join(SCRIPT_DIR, "tiny_mlp_b1_restructured.v")
MODULE = "TinyMLPB1"
HIDDEN = 32
ROWS = 256


def extract_t27c_functions(src_lines):
    """Return (header_comment, abyte_func, h_funcs) text from t27c output."""
    # Join to search; we need abyte block and h0..h31 blocks.
    text = "".join(src_lines)

    def block(func_name):
        # from '// function: <name>' to its closing 'endfunction' (exclusive of trailing blank)
        start = text.index(f"// function: {func_name}")
        end = text.index("endfunction", start) + len("endfunction")
        return text[start:end]

    abyte = block("abyte")
    h_funcs = []
    for j in range(HIDDEN):
        h_funcs.append(block(f"h{j}"))
    return abyte, h_funcs


def fmt_bias(b: int) -> str:
    if b >= 0:
        return f"y = y + {b};"
    return f"y = y - {-b};"


def emit_row_fn(k: int, w2_col, q_b2: int) -> str:
    """One layer-2 output row as its own Verilog function."""
    lines = []
    args = ", ".join(f"h{j}v" for j in range(HIDDEN))
    lines.append(f"    // output row {k}: y = sum_j W2[j][{k}] * h_j + {q_b2} (weights baked)")
    lines.append(f"    function signed [15:0] row{k};")
    for j in range(HIDDEN):
        lines.append(f"        input signed [15:0] h{j}v;")
    lines.append(f"        begin : row{k}_body")
    lines.append("            reg signed [15:0] y;")
    lines.append("            y = 16'sd0;")
    for j in range(HIDDEN):
        w = int(w2_col[j])
        if w == 1:
            lines.append(f"            y = y + h{j}v;")
        else:
            lines.append(f"            y = y - h{j}v;")
    lines.append(f"            {fmt_bias(q_b2)}")
    lines.append(f"            row{k} = y;")
    lines.append("        end")
    lines.append("    endfunction")
    return "\n".join(lines)


def main() -> None:
    with open(SRC_VERILOG) as f:
        src_lines = f.readlines()

    abyte_fn, h_fns = extract_t27c_functions(src_lines)

    w = load_b1()
    hidden = w["W1"].shape[1]
    out_dim = w["W2"].shape[1]
    assert hidden == HIDDEN and out_dim == ROWS

    w2_cols = [w["W2"][:, k] for k in range(ROWS)]
    b2 = [int(v) for v in w["b2"]]

    L = []
    L.append("// ============================================================================")
    L.append("// TinyMLPB1 — restructured for Yosys (PROC_DLATCH safe)")
    L.append("// abyte + h_j : verbatim from t27c gen-verilog output (Icarus-verified)")
    L.append("// row_k        : regenerated, same arithmetic as the .t27 spec")
    L.append("// One tiny assign per neuron / output row; flat ternary mux for `sel`.")
    L.append("// ============================================================================")
    L.append("")
    L.append("`timescale 1ns / 1ps")
    L.append("`default_nettype none")
    L.append("")
    L.append(f"module {MODULE} (")
    L.append("    input  wire        clk,")
    L.append("    input  wire        rst_n,")
    L.append("    input  wire        en,")
    for j in range(6):
        comma = ","  # sel follows every x port
        L.append(f"    input  wire [7:0] x{j}{comma}")
    L.append("    input  wire [7:0] sel,")
    L.append("    output wire        ready,")
    L.append("    output wire signed [15:0] result")
    L.append(");")
    L.append("")
    L.append("    assign ready = 1'b1;")
    L.append("")
    L.append("    // -------------------------------------------------------")
    L.append("    // Layer-1 activations: one tiny always_comb per neuron")
    L.append("    // -------------------------------------------------------")
    h_out = [f"h{j}_out" for j in range(HIDDEN)]
    h_args = ", ".join(f"x{j}" for j in range(6))
    for j in range(HIDDEN):
        L.append(f"    wire signed [15:0] {h_out[j]};")
        L.append(f"    assign {h_out[j]} = h{j}({h_args});")
    L.append("")
    L.append("    // -------------------------------------------------------")
    L.append("    // Layer-2 output rows: one assign per row (tiny combinational function)")
    L.append("    // -------------------------------------------------------")
    row_out = [f"row{k}_out" for k in range(ROWS)]
    h_list = ", ".join(h_out)
    for k in range(ROWS):
        L.append(f"    wire signed [15:0] {row_out[k]};")
        L.append(f"    assign {row_out[k]} = row{k}({h_list});")
    L.append("")
    L.append("    // -------------------------------------------------------")
    L.append("    // Row select: flat priority mux as nested ternary assign (no process)")
    L.append("    // -------------------------------------------------------")
    L.append(f"    assign result = sel == 8'd0 ? {row_out[0]} :")
    for k in range(1, ROWS - 1):
        L.append(f"                sel == 8'd{k} ? {row_out[k]} :")
    L.append(f"                {row_out[ROWS - 1]};")
    L.append("")
    L.append("    // -------------------------------------------------------")
    L.append("    // Function bodies")
    L.append("    // -------------------------------------------------------")
    L.append("")
    L.append(abyte_fn)
    L.append("")
    for fn in h_fns:
        L.append(fn)
        L.append("")
    for k in range(ROWS):
        L.append(emit_row_fn(k, w2_cols[k], b2[k]))
        L.append("")
    L.append("")
    L.append("endmodule")
    L.append("")
    L.append("`default_nettype wire")
    L.append("")

    with open(DST_VERILOG, "w") as f:
        f.write("\n".join(L) + "\n")

    print(f"wrote {DST_VERILOG} ({len(L)} lines)")
    print(f"  abyte + h0..h{HIDDEN-1} from t27c output")
    print(f"  row0..row{ROWS-1} regenerated (per-row functions)")
    print(f"  32 + {ROWS} always_comb blocks; flat mux for sel")


if __name__ == "__main__":
    main()
