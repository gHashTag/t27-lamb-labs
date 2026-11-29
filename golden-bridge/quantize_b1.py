#!/usr/bin/env python3
"""
golden-bridge/quantize_b1.py — B1 weight quantization from trained checkpoint.

Quantizes trained model weights to B1 binary weights {-1, +1} using sign function.
This is the first step of the B1↔GOLDEN bridge: trained checkpoint -> B1 weights.

Usage:
    python3 golden-bridge/quantize_b1.py --checkpoint <checkpoint_dir> --output <output_dir>

Output:
    output_dir/b1_weights.json     — quantized B1 weights {-1, +1}
    output_dir/b1_weights.npz      — NumPy array of B1 weights
    output_dir/quantize_manifest.json — quantization metadata
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np


def load_checkpoint(checkpoint_dir: str) -> dict:
    """Load model weights from checkpoint_dir/model.npz."""
    model_path = os.path.join(checkpoint_dir, "model.npz")
    if not os.path.exists(model_path):
        print(f"ERROR: model.npz not found in {checkpoint_dir}", file=sys.stderr)
        sys.exit(1)
    return np.load(model_path)


def quantize_b1(weights: np.ndarray) -> np.ndarray:
    """
    Quantize weights to B1 binary values {-1, +1} using sign function.

    Zero values are mapped to +1 (deterministic tie-breaking).
    """
    return np.where(weights >= 0, 1, -1).astype(np.int8)


def quantize_checkpoint(checkpoint: dict) -> dict:
    """Quantize all arrays in a checkpoint to B1."""
    quantized = {}
    for key in checkpoint.files:
        arr = checkpoint[key]
        quantized[key] = quantize_b1(arr)
    return quantized


def compute_weight_stats(weights: dict) -> dict:
    """Compute statistics for weight arrays."""
    stats = {}
    for key, arr in weights.items():
        stats[key] = {
            "shape": list(arr.shape),
            "dtype": str(arr.dtype),
            "min": float(arr.min()),
            "max": float(arr.max()),
            "mean": float(arr.mean()),
            "num_positive": int((arr > 0).sum()),
            "num_negative": int((arr < 0).sum()),
            "num_zero": int((arr == 0).sum()),
            "total": int(arr.size),
        }
    return stats


def sha256_file(path: str) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Quantize trained checkpoint weights to B1 {-1, +1}"
    )
    parser.add_argument(
        "--checkpoint", required=True,
        help="Path to checkpoint directory containing model.npz"
    )
    parser.add_argument(
        "--output", required=True,
        help="Output directory for B1 quantized weights"
    )
    args = parser.parse_args()

    # Load checkpoint
    checkpoint = load_checkpoint(args.checkpoint)

    # Quantize to B1
    quantized = quantize_checkpoint(checkpoint)

    # Compute stats before/after
    original_stats = compute_weight_stats({k: checkpoint[k] for k in checkpoint.files})
    quantized_stats = compute_weight_stats(quantized)

    # Save output
    os.makedirs(args.output, exist_ok=True)

    # Save as JSON (human-readable)
    b1_json = {}
    for key, arr in quantized.items():
        b1_json[key] = {
            "shape": list(arr.shape),
            "dtype": "int8",
            "values": arr.tolist(),
        }
    b1_json_path = os.path.join(args.output, "b1_weights.json")
    with open(b1_json_path, "w") as f:
        json.dump(b1_json, f, indent=2)

    # Save as NumPy (machine-readable)
    b1_npz_path = os.path.join(args.output, "b1_weights.npz")
    np.savez(b1_npz_path, **quantized)

    # Compute hashes
    json_hash = sha256_file(b1_json_path)
    npz_hash = sha256_file(b1_npz_path)

    # Manifest
    manifest = {
        "quantize_id": f"b1-quantize-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "source_checkpoint": args.checkpoint,
        "source_checkpoint_hash": "sha256:placeholder",
        "quantization_method": "sign",
        "b1_values": [-1, 1],
        "zero_mapping": 1,
        "artifacts": {
            "b1_weights_json": {
                "path": b1_json_path,
                "sha256": json_hash,
            },
            "b1_weights_npz": {
                "path": b1_npz_path,
                "sha256": npz_hash,
            },
        },
        "original_stats": original_stats,
        "quantized_stats": quantized_stats,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    manifest_path = os.path.join(args.output, "quantize_manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    # Summary
    total_original = sum(s["total"] for s in original_stats.values())
    total_quantized = sum(s["total"] for s in quantized_stats.values())
    total_pos = sum(s["num_positive"] for s in quantized_stats.values())
    total_neg = sum(s["num_negative"] for s in quantized_stats.values())

    print(f"B1 quantization complete:")
    print(f"  Source: {args.checkpoint}")
    print(f"  Output: {args.output}")
    print(f"  Total weights: {total_quantized}")
    print(f"  B1 +1 count: {total_pos} ({total_pos / total_quantized * 100:.1f}%)")
    print(f"  B1 -1 count: {total_neg} ({total_neg / total_quantized * 100:.1f}%)")
    print(f"  Manifest: {manifest_path}")
    print(f"  JSON hash: {json_hash}")
    print(f"  NPZ hash: {npz_hash}")


if __name__ == "__main__":
    main()