#!/usr/bin/env python3
"""
golden-bridge/export_weights.py — Export B1 quantized weights to .t27 spec.

Converts B1 {-1, +1} weight arrays into a .t27 spec that can be compiled
by t27c gen-verilog to produce synthesizable Verilog.

This is the second step of the B1↔GOLDEN bridge:
  trained checkpoint -> B1 weights -> .t27 spec -> t27c -> Verilog

Usage:
    python3 golden-bridge/export_weights.py --b1-weights <b1_weights.json> --output <output_dir>

Output:
    output_dir/b1_layer.t27       — .t27 spec with embedded B1 weight arrays
    output_dir/export_manifest.json — export metadata
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone


def load_b1_weights(b1_json_path: str) -> dict:
    """Load B1 weights from quantize_b1.py output JSON."""
    with open(b1_json_path) as f:
        data = json.load(f)
    weights = {}
    for key, info in data.items():
        weights[key] = {
            "shape": info["shape"],
            "values": info["values"],
        }
    return weights


def format_b1_array(name: str, values: list, shape: list) -> str:
    """Format a B1 weight array as a .t27 constant declaration."""
    # Flatten nested list if needed
    flat = _flatten(values)
    total = len(flat)

    # Format as .t27 array: name = [1, -1, 1, -1, ...]
    elements = ", ".join(str(int(v)) for v in flat)
    return f"const {name}[{total}] = [{elements}];"


def _flatten(nested):
    """Flatten a nested list to 1D."""
    result = []
    for item in nested:
        if isinstance(item, list):
            result.extend(_flatten(item))
        else:
            result.append(item)
    return result


def generate_t27_spec(weights: dict, module_name: str = "b1_layer") -> str:
    """Generate a .t27 spec with embedded B1 weight arrays."""
    lines = []
    lines.append("// ============================================================================")
    lines.append("// Generated from B1 quantized weights via golden-bridge/export_weights.py")
    lines.append("// DO NOT EDIT — regenerate from quantized checkpoint weights")
    lines.append("// phi^2 + 1/phi^2 = 3 | TRINITY")
    lines.append("// ============================================================================")
    lines.append("")
    lines.append(f"module {module_name}")
    lines.append("{")
    lines.append("")

    # Declare weight arrays
    for key, info in weights.items():
        array_name = f"w_{key}"
        lines.append(f"  // {key}: shape={info['shape']}, total={len(info['values'])}")
        lines.append(f"  {format_b1_array(array_name, info['values'], info['shape'])}")
        lines.append("")

    # Declare a compute function that uses the weights
    lines.append("  on_comb")
    lines.append("  {")
    lines.append("    // B1 weight lookup — weights are {-1, +1}")
    lines.append("    // t27c will generate Verilog with these as constant arrays")
    lines.append("    result = w_W1[0] * input[0] + w_W2[0] * input[1];")
    lines.append("  }")
    lines.append("")
    lines.append("  test")
    lines.append("  {")
    lines.append("    input = [1, -1];")
    lines.append("    invariant result == w_W1[0] + w_W2[0];")
    lines.append("  }")
    lines.append("")
    lines.append("}")

    return "\n".join(lines) + "\n"


def sha256_file(path: str) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export B1 quantized weights to .t27 spec"
    )
    parser.add_argument(
        "--b1-weights", required=True,
        help="Path to b1_weights.json from quantize_b1.py"
    )
    parser.add_argument(
        "--output", required=True,
        help="Output directory for .t27 spec"
    )
    parser.add_argument(
        "--module-name", default="b1_layer",
        help="Module name for generated .t27 spec"
    )
    args = parser.parse_args()

    # Load B1 weights
    weights = load_b1_weights(args.b1_weights)

    # Generate .t27 spec
    spec = generate_t27_spec(weights, args.module_name)

    # Save output
    os.makedirs(args.output, exist_ok=True)

    spec_path = os.path.join(args.output, f"{args.module_name}.t27")
    with open(spec_path, "w") as f:
        f.write(spec)

    spec_hash = sha256_file(spec_path)

    # Manifest
    total_weights = sum(len(info["values"]) for info in weights.values())
    manifest = {
        "export_id": f"b1-export-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "source_b1_weights": args.b1_weights,
        "module_name": args.module_name,
        "spec_path": spec_path,
        "spec_sha256": spec_hash,
        "weight_arrays": len(weights),
        "total_weights": total_weights,
        "b1_values": [-1, 1],
        "next_steps": [
            "t27c gen-verilog <spec> > output.v",
            "iverilog -g2012 -o test testbench.v output.v",
            "vvp test",
            "yosys -p 'read_verilog output.v; synth_xilinx -top <module>'",
        ],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    manifest_path = os.path.join(args.output, "export_manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"B1 weight export complete:")
    print(f"  Source: {args.b1_weights}")
    print(f"  Output: {spec_path}")
    print(f"  Module: {args.module_name}")
    print(f"  Weight arrays: {len(weights)}")
    print(f"  Total weights: {total_weights}")
    print(f"  SHA-256: {spec_hash}")
    print(f"  Manifest: {manifest_path}")
    print("")
    print("Next steps:")
    print(f"  t27c gen-verilog {spec_path} > {args.output}/{args.module_name}.v")
    print(f"  iverilog -g2012 -o /tmp/b1_test {args.output}/b1/tests/test_*.v {args.output}/{args.module_name}.v")
    print(f"  yosys -p 'read_verilog {args.output}/{args.module_name}.v; synth_xilinx -top {args.module_name}'")


if __name__ == "__main__":
    main()