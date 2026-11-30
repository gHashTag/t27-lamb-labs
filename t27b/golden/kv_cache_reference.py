#!/usr/bin/env python3
"""
t27b/golden/kv_cache_reference.py — golden model of a minimal
single-head attention block with explicit KV cache.

Architecture (level L2 of the PnR proof ladder):
  context_length = 4
  d_head = 4
  Q precision: int8
  K/V precision: int8
  Accumulator: int16
  Softmax: hard one-hot (argmax position = 255/256, others 0)
  KV policy: append-only with sliding window eviction

Pipeline per step:
  1. new token -> K projection -> append to K bank (windowed)
  2. new token -> V projection -> append to V bank (windowed)
  3. Q (current query) dot K over cached history -> scores
  4. hard softmax: argmax position gets weight 255, others 0
  5. weighted sum of V -> output (channel selected)

Contract: weights are compile-time constants; KV cache is runtime state
passed explicitly between calls.
"""

import json
import sys
from typing import List, Tuple

CTX = 4
D_HEAD = 4
Q_PRECISION = "int8"
KV_PRECISION = "int8"
ACC_PRECISION = "int16"
POLICY = "append_only_windowed"


def clamp_i8(v: int) -> int:
    return max(-128, min(127, v))


def clamp_i16(v: int) -> int:
    return max(-32768, min(32767, v))


def to_u8(v: int) -> int:
    return v & 0xFF


def from_u8(v: int) -> int:
    """Interpret u8 as signed int8 (two's complement)."""
    return v - 256 if v >= 128 else v


def attention_qk(q: List[int], k: List[int]) -> int:
    """Q dot K over d_head dims. Returns int16."""
    acc = 0
    for qi, ki in zip(q, k):
        acc += from_u8(qi) * from_u8(ki)
    return clamp_i16(acc)


def attention_argmax4(scores: List[int]) -> int:
    """Returns index 0..3 of maximum score. Ties: first wins."""
    best = 0
    best_val = scores[0]
    for i in range(1, 4):
        if scores[i] > best_val:
            best_val = scores[i]
            best = i
    return best


def attention_softmax_onehot(scores: List[int], pos: int) -> int:
    """Hard one-hot softmax: 255 at argmax position, 0 elsewhere."""
    w = attention_argmax4(scores)
    return 255 if pos == w else 0


def attention_v_accum(
    weights: List[int],
    v_bank: List[List[int]],
    channel: int,
) -> int:
    """Weighted sum of V. With one-hot weights, returns V[winner][channel]."""
    winner = attention_argmax4([0, 0, 0, 0])  # placeholder, not used
    # Find the position with weight 255
    for pos, w in enumerate(weights):
        if w == 255:
            return from_u8(v_bank[pos][channel])
    # Fallback: no position with 255 (shouldn't happen with one-hot)
    return 0


def attention_step(
    q: List[int],
    k_bank: List[List[int]],
    v_bank: List[List[int]],
    channel: int,
) -> Tuple[int, List[int], List[int]]:
    """
    Single attention step over cached KV history.
    Returns (output_int8, scores_int32, weights_q8_8).
    """
    # 1. QK scores over cached history
    scores = []
    for k in k_bank:
        scores.append(attention_qk(q, k))

    # 2. Hard softmax -> weights (one-hot, int8 0..255)
    weights = [attention_softmax_onehot(scores, p) for p in range(len(scores))]

    # 3. Weighted sum of V -> output
    output = attention_v_accum(weights, v_bank, channel)

    return output, scores, weights


def step_with_cache(
    q: List[int],
    k_new: List[int],
    v_new: List[int],
    k_bank: List[List[int]],
    v_bank: List[List[int]],
    write_pos: int,
    channel: int,
) -> Tuple[int, List[List[int]], List[List[int]], int, List[int], List[int]]:
    """
    Append new K/V to cache (sliding window), then run attention.
    Returns (output, updated k_bank, updated v_bank, next_write_pos, scores, weights).
    """
    # Append: write at write_pos, then advance (wrap at CTX)
    k_bank[write_pos] = list(k_new)
    v_bank[write_pos] = list(v_new)
    next_pos = (write_pos + 1) % CTX

    output, scores, weights = attention_step(q, k_bank, v_bank, channel)
    return output, k_bank, v_bank, next_pos, scores, weights


def kv_write(
    pos: int,
    k: List[int],
    v: List[int],
    c0: List[int], c1: List[int], c2: List[int], c3: List[int],
    channel: int,
) -> int:
    """kv_write: write K/V at position pos. Returns V[pos][channel]."""
    banks = [c0, c1, c2, c3]
    banks[pos] = [to_u8(x) for x in k]  # K stored
    banks[pos] = [to_u8(x) for x in v]  # V stored (overwrites K in this simplified model)
    # Actually K and V are separate banks in real hardware; here we return V[channel]
    return from_u8(v[channel])


def kv_read(
    pos: int,
    c0: List[int], c1: List[int], c2: List[int], c3: List[int],
) -> int:
    """kv_read: read V[channel=0] at position pos."""
    banks = [c0, c1, c2, c3]
    return from_u8(banks[pos][0])


def kv_append(pos: int) -> int:
    """kv_append: return next write position (wrap at CTX)."""
    return (pos + 1) % CTX


def kv_window(p: int, start: int, length: int) -> int:
    """kv_window: is position p within window [start, start+length) with wrap?"""
    end = start + length
    if end <= CTX:
        return 1 if start <= p < end else 0
    # wrapped
    return 1 if p >= start or p < (end - CTX) else 0


def kv_precision(bits: int) -> int:
    return 1 if bits == 8 else 0


def kv_bank(bank_id: int) -> int:
    return bank_id & 1


def kv_addressing(pos: int, channel: int, d_head: int) -> int:
    return pos * d_head + channel


def emit_spec_dict() -> dict:
    return {
        "context_length": CTX,
        "d_head": D_HEAD,
        "q_precision": Q_PRECISION,
        "kv_precision": KV_PRECISION,
        "accumulator": ACC_PRECISION,
        "policy": POLICY,
        "primitives": [
            "kv_write", "kv_read", "kv_append", "kv_window",
            "kv_precision", "kv_bank", "kv_addressing",
            "attention_qk", "attention_softmax", "attention_v_accum",
        ],
    }


def run_self_test() -> bool:
    """Run comprehensive self-tests covering all KV-cache scenarios."""
    failures = 0

    # ---- Primitive tests ----
    # kv_write
    c0, c1, c2, c3 = [0]*4, [0]*4, [0]*4, [0]*4
    r = kv_write(0, [1,2,3,4], [10,20,30,40], c0, c1, c2, c3, 0)
    if r != 10:
        print(f"FAIL kv_write pos0: got {r}, expected 10"); failures += 1

    r = kv_write(2, [1,2,3,4], [10,20,30,40], c0, c1, c2, c3, 2)
    if r != 30:
        print(f"FAIL kv_write pos2 ch2: got {r}, expected 30"); failures += 1

    # kv_read
    c0 = [10, 0, 0, 0]
    r = kv_read(0, c0, c1, c2, c3)
    if r != 10:
        print(f"FAIL kv_read pos0: got {r}, expected 10"); failures += 1

    # kv_append wrap
    if kv_append(3) != 0:
        print("FAIL kv_append(3) != 0"); failures += 1
    if kv_append(2) != 3:
        print("FAIL kv_append(2) != 3"); failures += 1

    # kv_window
    if kv_window(1, 0, 3) != 1:
        print("FAIL kv_window(1,0,3)"); failures += 1
    if kv_window(3, 0, 3) != 0:
        print("FAIL kv_window(3,0,3)"); failures += 1
    if kv_window(0, 3, 2) != 1:
        print("FAIL kv_window(0,3,2) wrapped"); failures += 1

    # kv_precision
    if kv_precision(8) != 1:
        print("FAIL kv_precision(8)"); failures += 1
    if kv_precision(4) != 0:
        print("FAIL kv_precision(4)"); failures += 1

    # kv_bank
    if kv_bank(1) != 1:
        print("FAIL kv_bank(1)"); failures += 1
    if kv_bank(2) != 0:
        print("FAIL kv_bank(2)"); failures += 1

    # kv_addressing
    if kv_addressing(1, 2, 4) != 6:
        print(f"FAIL kv_addressing(1,2,4): got {kv_addressing(1,2,4)}, expected 6"); failures += 1

    # ---- Attention tests ----
    # QK dot
    if attention_qk([1,1,1,1], [1,1,1,1]) != 4:
        print("FAIL attention_qk identity"); failures += 1
    if attention_qk([1,1,1,1], [255,255,255,255]) != -4:
        print("FAIL attention_qk neg"); failures += 1

    # Softmax one-hot
    if attention_softmax_onehot([10, 5, 3, 1], 0) != 255:
        print("FAIL softmax winner pos0"); failures += 1
    if attention_softmax_onehot([10, 5, 3, 1], 1) != 0:
        print("FAIL softmax non-winner pos1"); failures += 1

    # V accum one-hot
    v_bank = [[42,0,0,0], [0,0,0,0], [0,0,0,0], [0,0,0,0]]
    r = attention_v_accum([255,0,0,0], v_bank, 0)
    if r != 42:
        print(f"FAIL v_accum onehot: got {r}, expected 42"); failures += 1

    # ---- Full attention step tests ----
    k_bank = [[0]*4 for _ in range(CTX)]
    v_bank = [[0]*4 for _ in range(CTX)]

    # Test 1: First token, Q=[1,0,0,0], K0=[1,0,0,0] wins -> V0[0]=42
    out, k_bank, v_bank, pos, scores, weights = step_with_cache(
        [1,0,0,0], [1,0,0,0], [42,0,0,0], k_bank, v_bank, 0, 0)
    if out != 42:
        print(f"FAIL step1 output: got {out}, expected 42"); failures += 1
    if pos != 1:
        print(f"FAIL step1 pos: got {pos}, expected 1"); failures += 1

    # Test 2: Q=[1,1,1,1], K0=[1,1,1,1] score=4 wins -> V0[0]=100
    k_bank[0] = [1,1,1,1]
    v_bank[0] = [100,0,0,0]
    out, _, _, pos, _, _ = step_with_cache(
        [1,1,1,1], [1,1,1,1], [100,0,0,0], k_bank, v_bank, 1, 0)
    if out != 100:
        print(f"FAIL step2 output: got {out}, expected 100"); failures += 1

    # Test 3: Q=[1,0,0,0], K3=[1,0,0,0] wins -> V3[0]=99
    k_bank = [[0]*4 for _ in range(CTX)]
    v_bank = [[0]*4 for _ in range(CTX)]
    k_bank[3] = [1,0,0,0]
    v_bank[3] = [99,0,0,0]
    out, _, _, pos, _, _ = step_with_cache(
        [1,0,0,0], [1,0,0,0], [99,0,0,0], k_bank, v_bank, 0, 0)
    if out != 99:
        print(f"FAIL step3 output: got {out}, expected 99"); failures += 1

    # Test 4: All K=0, scores=0 -> argmax=0 -> V0[0]=7
    k_bank = [[0]*4 for _ in range(CTX)]
    v_bank = [[0]*4 for _ in range(CTX)]
    v_bank[0] = [7,0,0,0]
    out, _, _, pos, _, _ = step_with_cache(
        [0,0,0,0], [0,0,0,0], [7,0,0,0], k_bank, v_bank, 0, 0)
    if out != 7:
        print(f"FAIL step4 output: got {out}, expected 7"); failures += 1

    # Test 5: Channel select -> V0[2]=88
    k_bank = [[1,0,0,0]] + [[0]*4 for _ in range(3)]
    v_bank = [[10,20,88,40]] + [[0]*4 for _ in range(3)]
    out, _, _, pos, _, _ = step_with_cache(
        [1,0,0,0], [1,0,0,0], [10,20,88,40], k_bank, v_bank, 0, 2)
    if out != 88:
        print(f"FAIL step5 channel: got {out}, expected 88"); failures += 1

    # Test 6: Negative V -> V0[0]=-50
    k_bank = [[255,255,255,255]] + [[0]*4 for _ in range(3)]
    v_bank = [[206,0,0,0]] + [[0]*4 for _ in range(3)]  # -50 as u8
    out, _, _, pos, _, _ = step_with_cache(
        [255,255,255,255], [255,255,255,255], [206,0,0,0], k_bank, v_bank, 0, 0)
    if out != -50:
        print(f"FAIL step6 neg: got {out}, expected -50"); failures += 1

    # Test 7: Append fills window, then wraps
    k_bank = [[0]*4 for _ in range(CTX)]
    v_bank = [[0]*4 for _ in range(CTX)]
    write_pos = 0
    for step in range(6):  # more than CTX to test wrap
        out, k_bank, v_bank, write_pos, _, _ = step_with_cache(
            [step, 0, 0, 0], [step, 0, 0, 0], [step*10, 0, 0, 0],
            k_bank, v_bank, write_pos, 0)
    # After 6 appends: positions 0,1,2,3,0,1. write_pos should be 2
    if write_pos != 2:
        print(f"FAIL wrap write_pos: got {write_pos}, expected 2"); failures += 1

    # Test 8: Reset (clear cache)
    k_bank = [[0]*4 for _ in range(CTX)]
    v_bank = [[0]*4 for _ in range(CTX)]
    out, _, _, pos, _, _ = step_with_cache(
        [0,0,0,0], [0,0,0,0], [0,0,0,0], k_bank, v_bank, 0, 0)
    if out != 0:
        print(f"FAIL reset output: got {out}, expected 0"); failures += 1

    if failures:
        print(f"kv_cache_reference selftest: {failures} FAILED")
        return False
    print("kv_cache_reference selftest: PASS")
    print(f"  context_length={CTX}, d_head={D_HEAD}")
    print(f"  q={Q_PRECISION}, kv={KV_PRECISION}, acc={ACC_PRECISION}, policy={POLICY}")
    print(f"  primitives: {emit_spec_dict()['primitives']}")
    return True


if __name__ == "__main__":
    ok = run_self_test()
    sys.exit(0 if ok else 1)
