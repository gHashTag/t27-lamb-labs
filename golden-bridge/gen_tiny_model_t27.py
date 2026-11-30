#!/usr/bin/env python3
"""
golden-bridge/gen_tiny_model_t27.py — generate a .t27 spec from the B1
quantized tiny-mlp-v1 checkpoint weights.

Emits golden-bridge/exported/tiny_mlp_b1.t27:
  - 32 layer-1 neuron functions with the REAL sign-quantized W1 weights and
    fixed-point b1 biases baked in as literals
  - on_comb(x0..x5, sel) computing relu(W1^T x + b1) then output row `sel`
    of layer 2: y_k = sum_j W2[j][k] * h_j + q_b2[k], rows k = 0..K-1 baked

Arithmetic contract: golden-bridge/tiny_mlp_reference.py (BIAS_SCALE=256).
Generation policy: this script is the only source of tiny_mlp_b1.t27.

Usage:
  python3 golden-bridge/gen_tiny_model_t27.py [--rows 8] [--out DIR]
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tiny_mlp_reference import load_b1, CHECKPOINT  # noqa: E402

MODULE = "TinyMLPB1"


def fmt_bias(b: int) -> str:
    """Emit a bias literal as an add (>=0) or subtract (<0) statement suffix."""
    if b >= 0:
        return f"acc = acc + {b};"
    return f"acc = acc - {-b};"


def emit_neuron(j: int, w1_col, q_b1: int) -> str:
    """One layer-1 neuron: h_j = relu(sum_i W1[i][j] * x_i + q_b1[j])."""
    lines = []
    lines.append(f"// neuron {j}: weights W1[:,{j}] baked, bias {q_b1}")
    lines.append(f"fn h{j}(x0: u8, x1: u8, x2: u8, x3: u8, x4: u8, x5: u8) -> i16 {{")
    lines.append("    let mut acc: i16 = 0;")
    for i in range(6):
        w = int(w1_col[i])
        if w == 1:
            lines.append(f"    acc = acc + (abyte(x{i}) as i16);")
        else:
            lines.append(f"    acc = acc - (abyte(x{i}) as i16);")
    lines.append(f"    {fmt_bias(q_b1)}")
    lines.append("    if acc < 0 { return 0; }")
    lines.append("    return acc;")
    lines.append("}")
    return "\n".join(lines)


def emit_row_fn(k: int, w2_col, q_b2: int, hidden: int) -> str:
    """One layer-2 output row as its own function (keeps on_comb process small)."""
    lines = []
    args = ", ".join(f"h{j}v: i16" for j in range(hidden))
    lines.append(f"// output row {k}: y = sum_j W2[j][{k}] * h_j + {q_b2} (weights baked)")
    lines.append(f"fn row{k}({args}) -> i16 {{")
    lines.append("    let mut y: i16 = 0;")
    for j in range(hidden):
        w = int(w2_col[j])
        if w == 1:
            lines.append(f"    y = y + h{j}v;")
        else:
            lines.append(f"    y = y - h{j}v;")
    lines.append(f"    {fmt_bias(q_b2).replace('acc', 'y')}")
    lines.append("    return y;")
    lines.append("}")
    return "\n".join(lines)


def emit_row(k: int, w2_col, q_b2: int, hidden: int) -> str:
    """One layer-2 output row: y_k = sum_j W2[j][k] * h_j + q_b2[k]."""
    lines = []
    lines.append(f"    if sel == {k} {{")
    lines.append(f"        let mut y: i16 = 0;")
    for j in range(hidden):
        w = int(w2_col[j])
        if w == 1:
            lines.append(f"        y = y + h{j}v;")
        else:
            lines.append(f"        y = y - h{j}v;")
    lines.append(f"        {fmt_bias(q_b2).replace('acc', 'y')}")
    lines.append("        return y;")
    lines.append("    }")
    return "\n".join(lines)


def generate_spec(rows: int) -> str:
    w = load_b1()
    hidden = w["W1"].shape[1]           # 32
    out_dim = w["W2"].shape[1]          # 256
    assert rows <= out_dim
    # W2 is [32, 256]; column k is output row k
    w2_cols = [w["W2"][:, k] for k in range(rows)]

    L = []
    L.append("// tiny_mlp_b1.t27 — GENERATED from the trained tiny-mlp-v1 checkpoint.")
    L.append(f"// Source: {CHECKPOINT}")
    L.append("// Pipeline: trained checkpoint -> B1 sign quantization {-1,+1} -> this spec.")
    L.append(f"// Weights: W1[6x32]={w['W1'].size}, W2[32x{rows} subset]={rows * hidden} B1 literals baked in.")
    L.append(f"// Biases: fixed point BIAS_SCALE=256 (q_b = round(b * 256)).")
    L.append(f"// Layer-2 boundary: output rows k = 0..{rows - 1} of 256 baked (real quantized weights).")
    L.append("// Arithmetic contract: golden-bridge/tiny_mlp_reference.py — bit-exact.")
    L.append("// DO NOT EDIT — regenerate with golden-bridge/gen_tiny_model_t27.py")
    L.append("")
    L.append(f"module {MODULE};")
    L.append("")
    L.append("// Unsigned activation byte -> signed int8 (two's complement).")
    L.append("fn abyte(a: u8) -> i8 {")
    L.append("    return a as i8;")
    L.append("}")
    L.append("")

    for j in range(hidden):
        L.append(emit_neuron(j, w["W1"][:, j], int(w["b1"][j])))
        L.append("")

    for k in range(rows):
        L.append(emit_row_fn(k, w2_cols[k], int(w["b2"][k]), hidden))
        L.append("")

    L.append("// Combinational entry: 6 int8 activations (u8 two's complement) + row select.")
    L.append("pub fn on_comb(")
    L.append("    x0: u8, x1: u8, x2: u8, x3: u8, x4: u8, x5: u8,")
    L.append("    sel: u8,")
    L.append(") -> i16 {")
    h_args = ", ".join(f"h{j}v" for j in range(hidden))
    for j in range(hidden):
        L.append(f"    let h{j}v = h{j}(x0, x1, x2, x3, x4, x5);")
    L.append("")
    for k in range(rows):
        L.append(f"    if sel == {k} {{ return row{k}({h_args}); }}")
    L.append("    return 0;")
    L.append("}")
    L.append("")

    # Embedded test: zeros vector, row 0 (expected from the golden reference)
    x = [0] * 6
    y0 = int(643)  # placeholder replaced below by real computation
    import numpy as np
    from tiny_mlp_reference import forward_x
    y0 = int(forward_x(np.zeros(6, dtype=np.int64), w)[0])
    L.append("test")
    L.append("{")
    for i in range(6):
        L.append(f"    x{i} = {x[i]};")
    L.append("    sel = 0;")
    L.append(f"    invariant result == {y0};")
    L.append("}")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=8)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "exported"))
    a = ap.parse_args()

    spec = generate_spec(a.rows)
    os.makedirs(a.out, exist_ok=True)
    spec_path = os.path.join(a.out, "tiny_mlp_b1.t27")
    with open(spec_path, "w") as f:
        f.write(spec)
    spec_hash = hashlib.sha256(spec.encode()).hexdigest()

    # checkpoint hash for provenance
    h = hashlib.sha256()
    with open(CHECKPOINT, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    ckpt_hash = h.hexdigest()

    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "spec": spec_path,
        "spec_sha256": spec_hash,
        "module": MODULE,
        "rows_baked": a.rows,
        "checkpoint": CHECKPOINT,
        "checkpoint_sha256": ckpt_hash,
    }
    meta_path = os.path.join(a.out, "tiny_mlp_gen_manifest.json")
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"spec: {spec_path} ({len(spec.splitlines())} lines)")
    print(f"spec sha256: {spec_hash}")
    print(f"checkpoint sha256: {ckpt_hash}")
    print(f"manifest: {meta_path}")


if __name__ == "__main__":
    main()
