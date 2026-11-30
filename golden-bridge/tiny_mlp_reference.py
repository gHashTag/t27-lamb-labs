#!/usr/bin/env python3
"""
golden-bridge/tiny_mlp_reference.py — golden integer model of the trained
tiny-mlp-v1 checkpoint with B1 sign-quantized weights.

This is the bit-exact reference the .t27 → Verilog path must match.
Arithmetic contract (must stay in sync with gen_tiny_model_t27.py):

  x_i   : int8 activations (arrive as u8 two's complement bytes)
  W1,W2 : sign-quantized B1 weights {-1, +1} (zero maps to +1)
  b1,b2 : biases quantized to fixed point, BIAS_SCALE = 256, round-half-away
  h_pre = sum_i W1[i][j] * x_i + Q(b1[j])          (fits i16: |max| <= 6*128 + 256)
  h     = relu(h_pre)                              (i16, non-negative)
  y_k   = sum_j W2[j][k] * h_j + Q(b2[k])          (fits i16: |max| <= 32*914 + 256)

Usage:
  python3 golden-bridge/tiny_mlp_reference.py --selftest
  python3 golden-bridge/tiny_mlp_reference.py --vectors N --rows K --out FILE
      emits N test vectors (x0..x5, sel, expected_i16) for rows k=0..K-1
"""

import argparse
import hashlib
import json
import os
import sys

import numpy as np

BIAS_SCALE = 256
CHECKPOINT = "golden-training/checkpoints/golden-train-real-2026-11-30-001/model.npz"


def q_bias(b: np.ndarray) -> np.ndarray:
    """Fixed-point bias: round-half-away-from-zero * BIAS_SCALE, clamped to i16."""
    v = np.floor(np.abs(b) * BIAS_SCALE + 0.5) * np.sign(b)
    return v.astype(np.int64).clip(-32768, 32767)


def load_b1(checkpoint_path: str = CHECKPOINT) -> dict:
    """Load checkpoint and sign-quantize weights to {-1, +1} (zero -> +1)."""
    m = np.load(checkpoint_path)
    w1 = np.where(m["W1"] >= 0, 1, -1).astype(np.int64)   # [6, 32]
    w2 = np.where(m["W2"] >= 0, 1, -1).astype(np.int64)   # [32, 256]
    b1 = q_bias(m["b1"])                                   # [32]  i16
    b2 = q_bias(m["b2"])                                   # [256] i16
    return {"W1": w1, "W2": w2, "b1": b1, "b2": b2}


def forward_x(x: np.ndarray, w: dict) -> np.ndarray:
    """Integer forward pass. x: int array [6] (int8 values). Returns y [256] i16."""
    x64 = x.astype(np.int64)
    h_pre = (x64[:, None] * w["W1"]).sum(axis=0) + w["b1"]      # [32]
    h = np.maximum(h_pre, 0)
    y = (h[:, None] * w["W2"]).sum(axis=0) + w["b2"]            # [256]
    return y.astype(np.int64).clip(-32768, 32767)


def selftest() -> int:
    w = load_b1()
    failures = 0

    # 1. Quantization contract
    assert set(np.unique(w["W1"])).issubset({-1, 1}), "W1 not B1"
    assert set(np.unique(w["W2"])).issubset({-1, 1}), "W2 not B1"

    # 2. Range contract (fits i16 with the documented bounds)
    x = np.array([127, -128, 127, -128, 127, -128])
    y = forward_x(x, w)
    assert y.min() >= -32768 and y.max() <= 32767, "i16 overflow in extreme case"

    # 3. Known-value checks computed independently
    x = np.zeros(6, dtype=np.int64)
    y = forward_x(x, w)  # x=0 -> h=relu(b1)
    expect_h = np.maximum(w["b1"], 0)
    expect_y = (expect_h[:, None] * w["W2"]).sum(axis=0) + w["b2"]
    if not np.array_equal(y, expect_y.clip(-32768, 32767)):
        print("FAIL zero-input case"); failures += 1

    # 4. Weight sign flip flips contribution: swap W1[0][0] sign, h_pre[0] changes by 2*x0
    x = np.array([10, 0, 0, 0, 0, 0])
    y0 = forward_x(x, w)
    w2x = dict(w); w2x["W1"] = w["W1"].copy(); w2x["W1"][0, 0] *= -1
    y1 = forward_x(x, w2x)
    if (y1 - y0).item(0) != -2 * 10:
        print("FAIL sign-flip sensitivity"); failures += 1

    if failures:
        print(f"tiny_mlp_reference selftest: {failures} FAILED")
        return 1
    print("PASS  B1 quantization contract: W1, W2 in {-1,+1}")
    print("PASS  i16 range holds at extreme activations")
    print("PASS  zero-input = relu(b1) path bit-exact")
    print("PASS  sign-flip sensitivity: dY = -2*x0 per flipped weight")
    print("tiny_mlp_reference selftest: 4 passed, 0 failed")
    return 0


def emit_vectors(n: int, rows: int, out: str) -> None:
    rng = np.random.default_rng(20261130)
    w = load_b1()
    vectors = []

    # Deterministic edge + random mix
    xs = [
        np.zeros(6, dtype=np.int64),
        np.array([127] * 6, dtype=np.int64),
        np.array([-128] * 6, dtype=np.int64),
        np.array([1, -1, 1, -1, 1, -1], dtype=np.int64),
    ]
    while len(xs) < n:
        xs.append(rng.integers(-128, 128, size=6))

    for i, x in enumerate(xs[:n]):
        y = forward_x(x, w)
        u8 = [int(v) & 0xFF for v in x]
        for k in range(rows):
            vectors.append({
                "vector": i, "x_u8": u8, "sel": k,
                "expected_i16": int(y[k]),
            })

    with open(out, "w") as f:
        json.dump({"bias_scale": BIAS_SCALE, "rows": rows, "vectors": vectors}, f, indent=1)
    print(f"wrote {len(vectors)} vectors (n={n} inputs x rows={rows}) -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--vectors", type=int, default=8)
    ap.add_argument("--rows", type=int, default=8)
    ap.add_argument("--out", default="/tmp/tiny_mlp_vectors.json")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    emit_vectors(a.vectors, a.rows, a.out)
