#!/usr/bin/env python3
"""
golden-training/structured/generate.py — Grammar-constrained decoding for .t27 generation.

Implements structured generation to eliminate structural BLOCKED cases:
- Grammar/template constraint: output must be valid .t27 body syntax
- EOS after final closing brace
- Mask tokens after EOS
- Retry on invalid structure (unbalanced braces, trailing junk, broken blocks)

Usage:
    python3 golden-training/structured/generate.py --model-output <raw_text> --validate
    python3 golden-training/structured/generate.py --model-output <raw_text> --constrain --output <constrained_text>
"""

import argparse
import re
import sys
from typing import Optional, Tuple


def count_braces(text: str) -> int:
    """Return net brace count: { = +1, } = -1. Zero means balanced."""
    return text.count("{") - text.count("}")


def is_balanced(text: str) -> bool:
    """Check if braces are balanced (net count zero, never negative in prefix)."""
    depth = 0
    for ch in text:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def find_final_brace(text: str) -> Optional[int]:
    """Return index of the final closing brace that brings net count to zero,
    or None if no such brace exists."""
    depth = 0
    for i, ch in enumerate(text):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
    return None


def extract_valid_body(text: str) -> Tuple[str, bool]:
    """
    Extract the valid .t27 body from raw model output.

    Rules:
    - Find the first { ... } balanced block starting from the first '{'
    - Everything after the final closing brace is trailing junk
    - Return (valid_body, is_valid) where is_valid indicates the body
      passed structural checks.

    A valid .t27 body must:
    1. Start with '{'
    2. Have balanced braces
    3. Contain at least one statement between braces
    """
    text = text.strip()

    # Find first opening brace
    first_brace = text.find("{")
    if first_brace == -1:
        return "", False

    # Find the matching closing brace (net depth returns to 0)
    final_brace = find_final_brace(text[first_brace:])
    if final_brace is None:
        return "", False

    final_brace_abs = first_brace + final_brace

    # Extract body including braces
    body = text[first_brace:final_brace_abs + 1]

    # Check balance
    if not is_balanced(body):
        return "", False

    # Check there's content between braces
    inner = body[1:-1].strip()
    if len(inner) == 0:
        return "", False

    # Trailing junk check
    trailing = text[final_brace_abs + 1:].strip()
    has_trailing_junk = len(trailing) > 0

    return body, not has_trailing_junk


def constrain_with_eos(text: str, eos_token: str = "<|eos|>") -> str:
    """
    Apply constrained decoding post-processing:
    1. Extract valid .t27 body
    2. Append EOS token after final closing brace
    3. Mask everything after EOS
    """
    body, is_valid = extract_valid_body(text)

    if not is_valid:
        # Return invalid marker — caller should retry
        return f"__INVALID_STRUCTURE__\n{text}"

    # Append EOS after final brace
    constrained = body + "\n" + eos_token + "\n"

    return constrained


def validate_t27_syntax(text: str) -> Tuple[bool, str]:
    """
    Basic .t27 syntax validation (pre-t27c check).

    Checks:
    - Balanced braces
    - Contains known keywords (on_comb, on_clock, test, invariant, bench)
    - No trailing content after final brace
    """
    if not is_balanced(text):
        return False, "unbalanced braces"

    first_brace = text.find("{")
    if first_brace == -1:
        return False, "no opening brace"

    final_brace = find_final_brace(text[first_brace:])
    if final_brace is None:
        return False, "no matching closing brace"

    final_brace_abs = first_brace + final_brace
    trailing = text[final_brace_abs + 1:].strip()
    if len(trailing) > 0:
        return False, f"trailing junk after final brace: {trailing[:50]}"

    # Check for at least one .t27 keyword
    keywords = ["on_comb", "on_clock", "test", "invariant", "bench", "fn"]
    has_keyword = any(kw in text for kw in keywords)
    if not has_keyword:
        return False, "no .t27 keywords found"

    return True, "ok"


def retry_generate(model_output: str, max_retries: int = 3) -> Tuple[str, int]:
    """
    Attempt to extract valid .t27 body from model output with retries.

    On each retry, tries progressively more aggressive extraction:
    1. First attempt: extract first balanced { ... } block
    2. Second attempt: try to fix by truncating at last balanced point
    3. Third attempt: return invalid marker

    Returns (constrained_text, num_attempts).
    """
    for attempt in range(1, max_retries + 1):
        body, is_valid = extract_valid_body(model_output)
        if is_valid:
            return constrain_with_eos(body), attempt

        # On retry, try to salvage by finding any balanced sub-block
        if attempt == 2:
            # Try finding the last balanced brace position
            depth = 0
            last_zero = -1
            for i, ch in enumerate(model_output):
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        last_zero = i
            if last_zero > 0:
                salvage = model_output[:last_zero + 1]
                ok, _ = validate_t27_syntax(salvage)
                if ok:
                    return constrain_with_eos(salvage), attempt

    return f"__INVALID_STRUCTURE__\n{model_output}", max_retries


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Grammar-constrained decoding for .t27 generation"
    )
    parser.add_argument(
        "--model-output", required=True,
        help="Raw model output text to constrain"
    )
    parser.add_argument(
        "--validate", action="store_true",
        help="Only validate, do not constrain"
    )
    parser.add_argument(
        "--constrain", action="store_true",
        help="Apply constrained decoding (extract body + EOS)"
    )
    parser.add_argument(
        "--output", help="Write constrained output to file"
    )
    parser.add_argument(
        "--eos", default="<|eos|>",
        help="EOS token string (default: <|eos|>)"
    )
    args = parser.parse_args()

    if args.validate:
        ok, reason = validate_t27_syntax(args.model_output)
        print(f"VALID: {ok}")
        print(f"REASON: {reason}")
        sys.exit(0 if ok else 1)

    if args.constrain:
        result, attempts = retry_generate(args.model_output)
        print(f"ATTEMPTS: {attempts}")
        print(result)
        if args.output:
            with open(args.output, "w") as f:
                f.write(result)
            print(f"Written to: {args.output}")
        sys.exit(0 if "__INVALID_STRUCTURE__" not in result else 1)

    # Default: validate + constrain
    ok, reason = validate_t27_syntax(args.model_output)
    print(f"PRE_VALIDATE: {ok} ({reason})")
    result, attempts = retry_generate(args.model_output)
    print(f"ATTEMPTS: {attempts}")
    print(result)
    if args.output:
        with open(args.output, "w") as f:
            f.write(result)
        print(f"Written to: {args.output}")
    sys.exit(0 if "__INVALID_STRUCTURE__" not in result else 1)


if __name__ == "__main__":
    main()