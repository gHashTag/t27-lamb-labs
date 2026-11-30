#!/usr/bin/env python3
"""Generate Icarus testbench + hex vector files for TinyMLPB1 (256 rows)."""
import json
import os

VEC = "/tmp/tiny_mlp_vectors_256.json"
OUT = "/tmp/tb_tiny_mlp"
os.makedirs(OUT, exist_ok=True)

with open(VEC) as f:
    data = json.load(f)
vecs = data["vectors"]
N = len(vecs)

in_lines, exp_lines = [], []
for v in vecs:
    x = v["x_u8"]; s = v["sel"]; e = v["expected_i16"]
    in_lines.append("".join(f"{b:02x}" for b in x) + f"{s:02x}")  # 56 bits: x0..x5,sel
    exp_lines.append(f"{e & 0xFFFF:04x}")                         # 16 bits expected

with open(os.path.join(OUT, "in.hex"), "w") as f:
    f.write("\n".join(in_lines) + "\n")
with open(os.path.join(OUT, "exp.hex"), "w") as f:
    f.write("\n".join(exp_lines) + "\n")

tb = f"""`timescale 1ns / 1ps
module tb_tiny_mlp_b1;
    reg [7:0] x0, x1, x2, x3, x4, x5;
    reg [7:0] sel;
    wire ready;
    wire signed [15:0] result;

    TinyMLPB1 dut (
        .clk(1'b0), .rst_n(1'b1), .en(1'b1),
        .x0(x0), .x1(x1), .x2(x2), .x3(x3), .x4(x4), .x5(x5),
        .sel(sel), .ready(ready), .result(result)
    );

    reg [55:0] in_vec [0:{N-1}];
    reg [15:0] exp_vec [0:{N-1}];
    integer i, errors, tests;

    initial begin
        $readmemh("{OUT}/in.hex", in_vec);
        $readmemh("{OUT}/exp.hex", exp_vec);
        errors = 0; tests = 0;
        for (i = 0; i < {N}; i = i + 1) begin
            {{x0, x1, x2, x3, x4, x5, sel}} = in_vec[i];
            #1;
            tests = tests + 1;
            if (result !== exp_vec[i]) begin
                errors = errors + 1;
                $display("FAIL vec %0d: sel=%0d x=%0d %0d %0d %0d %0d %0d result=%0d expected=%0d",
                         i, sel, x0, x1, x2, x3, x4, x5, result, exp_vec[i]);
            end
        end
        $display("TOTAL: %0d tests, %0d errors", tests, errors);
        if (errors == 0) $display("BITEXACT PASS: all %0d vectors match golden model", tests);
        $finish;
    end
endmodule
"""

with open(os.path.join(OUT, "tb_tiny_mlp_b1.v"), "w") as f:
    f.write(tb)

print(f"wrote {N} vectors -> {OUT}/in.hex, {OUT}/exp.hex")
print(f"wrote testbench -> {OUT}/tb_tiny_mlp_b1.v")
