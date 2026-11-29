#!/usr/bin/env python3
"""
golden-training/structured/metrics.py — Structural evaluation metrics for .t27 generation.

Metrics:
- parse_valid: does the output pass t27c parse
- compile_ok: does the output pass t27c test-report
- semantic_pass: does model output match expected ground truth
- eos_hit: does output end with EOS token after final brace
- trailing_junk_bytes: bytes of junk after final closing brace
- balanced_braces: are braces balanced

Usage:
    python3 golden-training/structured/metrics.py --model-output <text> --expected <text>
    python3 golden-training/structured/metrics.py --eval-file <eval.json> --t27c t27c
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional, Tuple


EOS_TOKEN = "<|eos|>"


def count_trailing_junk(text: str) -> int:
    """Return number of bytes after the final closing brace that brings net depth to 0."""
    depth = 0
    final_brace = -1
    for i, ch in enumerate(text):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                final_brace = i
    if final_brace < 0:
        return len(text.encode("utf-8"))
    trailing = text[final_brace + 1:]
    return len(trailing.encode("utf-8"))


def check_balanced_braces(text: str) -> bool:
    """Check if braces are balanced."""
    depth = 0
    for ch in text:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def check_eos_hit(text: str) -> bool:
    """Check if EOS token appears after the final closing brace."""
    depth = 0
    final_brace = -1
    for i, ch in enumerate(text):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                final_brace = i
    if final_brace < 0:
        return False
    after = text[final_brace + 1:]
    return EOS_TOKEN in after


def run_t27c_parse(text: str) -> Tuple[bool, str]:
    """Run t27c parse on the text. Returns (passed, stderr)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".t27", delete=False) as f:
        f.write(text)
        f.flush()
        tmp_path = f.name
    try:
        result = subprocess.run(
            ["t27c", "parse", tmp_path],
            capture_output=True, text=True, timeout=30
        )
        return result.returncode == 0, result.stderr
    except Exception as e:
        return False, str(e)
    finally:
        os.unlink(tmp_path)


def run_t27c_test_report(text: str) -> Tuple[bool, str]:
    """Run t27c test-report on the text. Returns (passed, stderr)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".t27", delete=False) as f:
        f.write(text)
        f.flush()
        tmp_path = f.name
    try:
        result = subprocess.run(
            ["t27c", "test-report", tmp_path],
            capture_output=True, text=True, timeout=90
        )
        return result.returncode == 0, result.stderr
    except Exception as e:
        return False, str(e)
    finally:
        os.unlink(tmp_path)


def compute_metrics(model_output: str, expected_output: Optional[str] = None,
                    use_t27c: bool = True) -> Dict:
    """Compute all structural metrics for a model output."""
    metrics: Dict = {}

    # Basic structural checks
    metrics["balanced_braces"] = check_balanced_braces(model_output)
    metrics["eos_hit"] = check_eos_hit(model_output)
    metrics["trailing_junk_bytes"] = count_trailing_junk(model_output)

    # Semantic pass: model output matches expected
    if expected_output is not None:
        metrics["semantic_pass"] = model_output.strip() == expected_output.strip()
    else:
        metrics["semantic_pass"] = None

    # t27c checks
    if use_t27c:
        parse_ok, parse_err = run_t27c_parse(model_output)
        metrics["parse_valid"] = parse_ok
        metrics["parse_error"] = parse_err if not parse_ok else ""

        compile_ok, compile_err = run_t27c_test_report(model_output)
        metrics["compile_ok"] = compile_ok
        metrics["compile_error"] = compile_err if not compile_ok else ""
    else:
        metrics["parse_valid"] = None
        metrics["compile_ok"] = None

    # Overall full_pass: all checks pass
    checks = [
        metrics["balanced_braces"],
        metrics["eos_hit"],
        metrics["trailing_junk_bytes"] == 0,
    ]
    if metrics["semantic_pass"] is not None:
        checks.append(metrics["semantic_pass"])
    if metrics["parse_valid"] is not None:
        checks.append(metrics["parse_valid"])
    if metrics["compile_ok"] is not None:
        checks.append(metrics["compile_ok"])

    metrics["full_pass"] = all(checks)
    metrics["check_count"] = len(checks)
    metrics["check_passed"] = sum(1 for c in checks if c)

    return metrics


def evaluate_file(eval_path: str, use_t27c: bool = True) -> Dict:
    """Evaluate all entries in a JSONL eval file."""
    results = []
    total = 0
    full_pass = 0

    with open(eval_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            entry = json.loads(line)
            model_output = entry.get("model_output", "")
            expected = entry.get("expected_output")
            m = compute_metrics(model_output, expected, use_t27c)
            m["pair_id"] = entry.get("pair_id", "unknown")
            m["family"] = entry.get("family", "unknown")
            results.append(m)
            total += 1
            if m["full_pass"]:
                full_pass += 1

    summary = {
        "total": total,
        "full_pass": full_pass,
        "full_pass_rate": full_pass / total if total > 0 else 0.0,
        "balanced_braces_rate": sum(1 for r in results if r["balanced_braces"]) / total if total > 0 else 0.0,
        "eos_hit_rate": sum(1 for r in results if r["eos_hit"]) / total if total > 0 else 0.0,
        "zero_trailing_junk_rate": sum(1 for r in results if r["trailing_junk_bytes"] == 0) / total if total > 0 else 0.0,
    }
    if use_t27c:
        summary["parse_valid_rate"] = sum(1 for r in results if r.get("parse_valid")) / total if total > 0 else 0.0
        summary["compile_ok_rate"] = sum(1 for r in results if r.get("compile_ok")) / total if total > 0 else 0.0

    return {"summary": summary, "results": results}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Structural evaluation metrics for .t27 generation"
    )
    parser.add_argument(
        "--model-output", help="Raw model output text to evaluate"
    )
    parser.add_argument(
        "--expected", help="Expected output text for semantic comparison"
    )
    parser.add_argument(
        "--eval-file", help="JSONL eval file to evaluate all entries"
    )
    parser.add_argument(
        "--no-t27c", action="store_true",
        help="Skip t27c parse/test-report checks"
    )
    args = parser.parse_args()

    if args.eval_file:
        result = evaluate_file(args.eval_file, use_t27c=not args.no_t27c)
        print(json.dumps(result, indent=2))
    elif args.model_output:
        m = compute_metrics(args.model_output, args.expected, use_t27c=not args.no_t27c)
        print(json.dumps(m, indent=2))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()