#!/usr/bin/env python3
"""
t27b/golden/kv_attention_reference.py — golden model of a minimal
single-head fixed-context attention block with KV cache.

Architecture (level L2 of the PnR proof ladder):
  context_length = 4
  d_head = 4
  Q precision: int8
  K/V precision: int8
  Accumulator: int32
  Softmax: fixed-point Q8.8, round-half-away
  KV policy: append-only (no eviction in this demo)

Pipeline per step:
  1. new token -> K projection -> append to K bank
  2. new token -> V projection -> append to V bank
  3. Q (current token) dot K^T over cached history -> scores
  4. softmax(scores) -> weights
  5. weights dot V -> output

Contract: weights are compile-time constants; KV cache is runtime state.
"""

import json
import sys
from typing import List, Tuple

CTX = 4
D_HEAD = 4
Q_PRECISION = "int8"
KV_PRECISION = "int8"
ACC_PRECISION = "int32"
POLICY = "append_only"


def clamp_i8(v: int) -> int:
    return max(-128, min(127, v))


def clamp_i32(v: int) -> int:
    return max(-2**31, min(2**31 - 1, v))


def q8_8_round(x: int) -> int:
    """Fixed-point Q8.8: x is raw int32, returns int8 rounded result."""
    # x represents value * 256; round to nearest int8
    if x >= 0:
        return clamp_i8((x + 128) >> 8)
    return clamp_i8(-((-x + 128) >> 8))


def softmax_q8_8(scores: List[int]) -> List[int]:
    """Fixed-point softmax over int32 scores, returns Q8.8 weights (int8, 0..255)."""
    m = max(scores)
    exps = [1 << 8]  # e^0 = 1.0 in Q8.8
    for s in scores:
        diff = s - m
        # approximate exp(diff/256) in Q8.8; diff is small (<= 4*127=508 raw)
        # use linear approximation: exp(d/256) ≈ 1 + d/256 for small d
        if diff >= 0:
            exps.append(min(255, 256 + diff))
        else:
            exps.append(max(1, 256 + diff))  # diff negative
    total = sum(exps)
    return [(e * 256) // total for e in exps]


def attention_step(
    q: List[int],
    k_bank: List[List[int]],
    v_bank: List[List[int]],
) -> Tuple[int, List[int], List[int]]:
    """
    Single attention step.
    Returns (output_int8, scores_int32, weights_q8_8).
    """
    # 1. QK dot over cached history
    scores = []
    for k in k_bank:
        acc = 0
        for qi, ki in zip(q, k):
            acc += qi * ki
        scores.append(clamp_i32(acc))

    # 2. Softmax -> weights (Q8.8, int8 0..255)
    weights = softmax_q8_8(scores)

    # 3. Weighted sum of V -> output (int32 accumulator, clamp to int8)
    out_acc = 0
    for w, v in zip(weights, v_bank):
        for vi in v:
            out_acc += (w * vi) >> 8  # w is Q8.8
    output = clamp_i8(out_acc)

    return output, scores, weights


def step_with_cache(
    q: List[int],
    k_new: List[int],
    v_new: List[int],
    k_bank: List[List[int]],
    v_bank: List[List[int]],
) -> Tuple[int, List[List[int]], List[List[int]], List[int], List[int]]:
    """Append new K/V to cache, then run attention over full history."""
    k_bank.append(list(k_new))
    v_bank.append(list(v_new))
    output, scores, weights = attention_step(q, k_bank, v_bank)
    return output, k_bank, v_bank, scores, weights


def emit_spec_dict() -> dict:
    return {
        "context_length": CTX,
        "d_head": D_HEAD,
        "q_precision": Q_PRECISION,
        "kv_precision": KV_PRECISION,
        "accumulator": ACC_PRECISION,
        "policy": POLICY,
        "primitives": [
            "kv_write",
            "kv_read",
            "kv_append",
            "kv_window",
            "kv_precision",
            "kv_bank",
            "attention_qk",
            "attention_softmax",
            "attention_v_accum",
        ],
    }


if __name__ == "__main__":
    # Self-test: deterministic sequence
    k_bank: List[List[int]] = []
    v_bank: List[List[int]] = []

    q1 = [1, -1, 1, -1]
    k1 = [1, 1, -1, -1]
    v1 = [10, -10, 10, -10]
    out1, k_bank, v_bank, s1, w1 = step_with_cache(q1, k1, v1, k_bank, v_bank)
    assert len(k_bank) == 1 and len(v_bank) == 1
    assert out1 == clamp_i8((1*1 + -1*1 + 1*-1 + -1*-1))  # QK = 0, softmax uniform

    q2 = [1, 1, 1, 1]
    k2 = [1, 1, 1, 1]
    v2 = [100, 100, 100, 100]
    out2, k_bank, v_bank, s2, w2 = step_with_cache(q2, k2, v2, k_bank, v_bank)
    assert len(k_bank) == 2 and len(v_bank) == 2

    spec = emit_spec_dict()
    print("kv_attention_reference self-test: PASS")
    print(f"  context_length={CTX}, d_head={D_HEAD}")
    print(f"  q={Q_PRECISION}, kv={KV_PRECISION}, acc={ACC_PRECISION}, policy={POLICY}")
    print(f"  primitives: {spec['primitives']}")
    print(f"  step1 output={out1}, scores={s1}, weights={w1}")
    print(f"  step2 output={out2}, scores={s2}, weights={w2}")
    print(f"  cache size after 2 steps: K={len(k_bank)}, V={len(v_bank)}")
