#!/usr/bin/env python3
"""
golden-training/structured/corpus_v9.py — Corpus-v9 structural family generator.

Generates synthetic training families that teach the model valid .t27 structure:
- if / else with braces
- nested blocks
- multi-line bodies
- return-only functions
- EOS after final brace
- No trailing junk

Target: corpus-v9 pairs where each example is (prompt, valid .t27 body + EOS).

Usage:
    python3 golden-training/structured/corpus_v9.py --count 100 --output corpus_v9.jsonl
"""

import argparse
import json
import random
import sys
from datetime import datetime, timezone
from typing import List, Dict, Optional


EOS_TOKEN = "<|eos|>"


def make_if_else_body(var_count: int = 2, nesting: int = 1) -> str:
    """Generate a valid if/else body with braces."""
    lines: List[str] = []
    indent = "    "

    # Variable declarations
    for i in range(var_count):
        lines.append(f"let x{i} = {i * 7 + 3};")

    # if / else chain
    lines.append(f"if x0 > 0 {{")
    lines.append(f"{indent}let y0 = x0 + 1;")
    if nesting > 1:
        lines.append(f"{indent}if x1 > 5 {{")
        lines.append(f"{indent}{indent}let y1 = x1 * 2;")
        lines.append(f"{indent}}}")
    lines.append(f"}} else {{")
    lines.append(f"{indent}let y0 = x0 - 1;")
    if nesting > 1:
        lines.append(f"{indent}if x1 <= 5 {{")
        lines.append(f"{indent}{indent}let y1 = x1 / 2;")
        lines.append(f"{indent}}}")
    lines.append(f"}}")

    # Return statement
    lines.append(f"return y0;")

    return "\n".join(lines)


def make_nested_block_body(depth: int = 3) -> str:
    """Generate a body with deeply nested blocks."""
    lines: List[str] = []
    lines.append("let acc = 0;")
    for d in range(depth):
        indent = "    " * d
        lines.append(f"{indent}if acc < 100 {{")
        lines.append(f"{indent}    let acc = acc + {d + 1};")
    for d in range(depth):
        indent = "    " * (depth - d - 1)
        lines.append(f"{indent}}}")
    lines.append("return acc;")
    return "\n".join(lines)


def make_multi_line_body() -> str:
    """Generate a multi-line body with multiple statements."""
    lines: List[str] = [
        "let a = 10;",
        "let b = 20;",
        "if a < b {",
        "    let c = a + b;",
        "    if c > 25 {",
        "        let d = c - 5;",
        "    }",
        "}",
        "return c;",
    ]
    return "\n".join(lines)


def make_return_only_body() -> str:
    """Generate a simple return-only function body."""
    return "let result = 42;\nreturn result;"


def make_complex_body() -> str:
    """Generate a complex body mixing all structures."""
    lines: List[str] = [
        "let x = 5;",
        "let y = 10;",
        "if x > 0 {",
        "    let z = x + y;",
        "    if z > 10 {",
        "        let w = z * 2;",
        "        if w > 30 {",
        "            return w;",
        "        }",
        "    }",
        "}",
        "return x;",
    ]
    return "\n".join(lines)


# Family generators: name -> generator function
FAMILIES = {
    "if_else_simple": lambda: make_if_else_body(var_count=2, nesting=1),
    "if_else_nested": lambda: make_if_else_body(var_count=3, nesting=2),
    "nested_blocks": lambda: make_nested_block_body(depth=3),
    "nested_blocks_deep": lambda: make_nested_block_body(depth=5),
    "multi_line": make_multi_line_body,
    "return_only": make_return_only_body,
    "complex": make_complex_body,
}

# Prompt templates for each family
PROMPTS = {
    "if_else_simple": "Write a .t27 on_comb block with two variables and an if/else that returns the adjusted value.",
    "if_else_nested": "Write a .t27 on_comb block with three variables, nested if/else, and return the final value.",
    "nested_blocks": "Write a .t27 on_comb block with deeply nested if blocks that accumulate a value.",
    "nested_blocks_deep": "Write a .t27 on_comb block with 5 levels of nested if blocks.",
    "multi_line": "Write a .t27 on_comb block with multiple statements including nested conditionals.",
    "return_only": "Write a .t27 on_comb block that declares one variable and returns it.",
    "complex": "Write a .t27 on_comb block with variables, nested conditionals, and early return.",
}


def generate_pair(family: str, seed: int) -> Dict:
    """Generate a single (prompt, completion) pair for corpus-v9."""
    rng = random.Random(seed)
    body = FAMILIES[family]()
    prompt = PROMPTS[family]
    completion = body + "\n" + EOS_TOKEN + "\n"

    return {
        "pair_id": f"corpus-v9-{family}-{seed:06d}",
        "family": family,
        "prompt": prompt,
        "completion": completion,
        "body": body,
        "eos_token": EOS_TOKEN,
        "seed": seed,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def generate_corpus(count_per_family: int = 20, families: Optional[List[str]] = None) -> List[Dict]:
    """Generate the full corpus-v9 dataset."""
    if families is None:
        families = list(FAMILIES.keys())

    pairs = []
    seed = 0
    for family in families:
        for i in range(count_per_family):
            pairs.append(generate_pair(family, seed))
            seed += 1

    return pairs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate corpus-v9 structural training families"
    )
    parser.add_argument(
        "--count", type=int, default=20,
        help="Number of pairs per family (default: 20)"
    )
    parser.add_argument(
        "--output", required=True,
        help="Output JSONL file path"
    )
    parser.add_argument(
        "--families", nargs="+",
        choices=list(FAMILIES.keys()),
        default=None,
        help="Families to generate (default: all)"
    )
    args = parser.parse_args()

    pairs = generate_corpus(count_per_family=args.count, families=args.families)

    # Write JSONL
    with open(args.output, "w") as f:
        for pair in pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    # Print summary
    family_counts = {}
    for p in pairs:
        fam = p["family"]
        family_counts[fam] = family_counts.get(fam, 0) + 1

    print(f"Corpus-v9 generated: {len(pairs)} pairs")
    print(f"Output: {args.output}")
    print("Per family:")
    for fam, cnt in sorted(family_counts.items()):
        print(f"  {fam}: {cnt}")


if __name__ == "__main__":
    main()