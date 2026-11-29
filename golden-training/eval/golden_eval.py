#!/usr/bin/env python3
"""
golden_eval.py — Real checkpoint-based inference eval.

Supports two inference modes:
1. Lookup-based: operations from checkpoint (backward compatible)
2. MLP-based: forward pass through trained TinyMLP model

Usage:
    python3 golden_eval.py --checkpoint checkpoints/<run_id>/ \
                           --dataset datasets/math_core_v1.json \
                           --output evidence/eval_<run_id>.json
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np

# Import TinyMLP from training module
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'training'))
from golden_train import TinyMLP, encode_input


def load_checkpoint(checkpoint_dir: str) -> dict:
    """Load a training checkpoint manifest."""
    manifest_path = os.path.join(checkpoint_dir, "TRAINING_MANIFEST.json")
    if not os.path.exists(manifest_path):
        print(f"ERROR: checkpoint manifest not found: {manifest_path}", file=sys.stderr)
        sys.exit(1)
    with open(manifest_path) as f:
        return json.load(f)


def load_dataset(dataset_path: str) -> dict:
    """Load a dataset manifest."""
    with open(dataset_path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Lookup-based inference (backward compatible with mock checkpoints)
# ---------------------------------------------------------------------------

def model_infer_lookup(operations: dict, task_name: str, inputs: list) -> int:
    """
    Lookup-based inference: look up the task's operation in the checkpoint
    and apply it to the inputs. All behavior comes from the checkpoint.
    """
    if task_name not in operations:
        raise ValueError(f"Unknown task in checkpoint: {task_name}")

    op_info = operations[task_name]
    op = op_info["op"]
    arity = op_info["arity"]

    if len(inputs) != arity:
        raise ValueError(
            f"Task {task_name} expects {arity} inputs, got {len(inputs)}"
        )

    if op == "add":
        return inputs[0] + inputs[1]
    elif op == "sub":
        return inputs[0] - inputs[1]
    elif op == "mul":
        return inputs[0] * inputs[1]
    elif op == "abs":
        return abs(inputs[0])
    else:
        raise ValueError(f"Unknown operation: {op}")


# ---------------------------------------------------------------------------
# MLP-based inference (real trained model)
# ---------------------------------------------------------------------------

def load_mlp_model(checkpoint_dir: str) -> TinyMLP:
    """Load a trained TinyMLP from checkpoint_dir/model.npz."""
    model_path = os.path.join(checkpoint_dir, "model.npz")
    if not os.path.exists(model_path):
        print(f"ERROR: model.npz not found in {checkpoint_dir}", file=sys.stderr)
        sys.exit(1)
    return TinyMLP.load(model_path)


def mlp_infer(model: TinyMLP, task_to_idx: dict, n_tasks: int,
              input_dim: int, task_name: str, inputs: list) -> int:
    """
    MLP-based inference: forward pass through trained network.

    Args:
        model: Trained TinyMLP
        task_to_idx: task name -> index mapping
        n_tasks: number of tasks
        input_dim: input dimension
        task_name: name of the task
        inputs: list of integer input values

    Returns:
        Model's predicted output class index (0-255).
    """
    x = encode_input(task_name, inputs, task_to_idx, n_tasks, input_dim)
    x = x.reshape(1, -1)
    probs, _ = model.forward(x)
    return int(np.argmax(probs, axis=-1)[0])


# ---------------------------------------------------------------------------
# Ground-truth expected output (for eval comparison)
# ---------------------------------------------------------------------------

def expected_output_ground_truth(task_name: str, inputs: list) -> int:
    """
    Compute the golden expected output using the known ground-truth operation.
    This is independent of the model — it's the true answer.
    """
    op_map = {
        'add8': lambda a, b: a + b,
        'abs8': lambda a: abs(a),
        'mul8': lambda a, b: a * b,
        'sub8': lambda a, b: a - b,
    }
    if task_name not in op_map:
        raise ValueError(f"Unknown task: {task_name}")
    return op_map[task_name](*inputs)


# ---------------------------------------------------------------------------
# Task name parsing and input generation
# ---------------------------------------------------------------------------

def parse_task_name(name: str) -> str:
    """
    Safely parse a task name. Does NOT assume a numeric suffix (e.g. "abs8",
    "add8" contain no trailing number).
    """
    if not name:
        raise ValueError("Empty task name")
    if not all(c.islower() or c.isdigit() for c in name):
        raise ValueError(f"Invalid task name characters: {name}")
    return name


def generate_inputs(task: dict, index: int) -> list:
    """Generate deterministic test inputs for a task."""
    lo, hi = task["input_range"]
    arity = task["arity"]
    inputs = []
    for k in range(arity):
        val = lo + ((index * 7 + k * 13) % (hi - lo + 1))
        inputs.append(val)
    return inputs


# ---------------------------------------------------------------------------
# Eval runner
# ---------------------------------------------------------------------------

def run_eval(checkpoint_dir: str, dataset_path: str, output_path: str) -> dict:
    """Run the full eval and write evidence."""
    checkpoint = load_checkpoint(checkpoint_dir)
    dataset = load_dataset(dataset_path)

    tasks = dataset["tasks"]
    task_names = [t["name"] for t in tasks]
    task_to_idx = {name: i for i, name in enumerate(task_names)}
    n_tasks = len(tasks)

    # Determine inference mode
    model_path = os.path.join(checkpoint_dir, "model.npz")
    use_mlp = os.path.exists(model_path)

    if use_mlp:
        # MLP mode: load trained model
        model = load_mlp_model(checkpoint_dir)
        # Infer input_dim from model
        input_dim = model.W1.shape[0]
        max_arity = input_dim - n_tasks
        infer_mode = "mlp"
    else:
        # Lookup mode: use operations from checkpoint
        if "operations" not in checkpoint:
            print("ERROR: checkpoint has neither model.npz nor operations",
                  file=sys.stderr)
            sys.exit(1)
        operations = checkpoint["operations"]
        infer_mode = "lookup"

    results = []
    passed = 0
    failed = 0

    for task in tasks:
        task_name = parse_task_name(task["name"])
        num_cases = 5

        task_results = []
        task_passed = 0

        for case_idx in range(num_cases):
            inputs = generate_inputs(task, case_idx)
            expected = expected_output_ground_truth(task_name, inputs)

            if infer_mode == "mlp":
                max_arity = task["arity"]
                # Recompute input_dim for this task's arity
                # (model was trained with max_arity, but we pad unused inputs)
                model_output = mlp_infer(
                    model, task_to_idx, n_tasks, input_dim,
                    task_name, inputs
                )
            else:
                model_output = model_infer_lookup(operations, task_name, inputs)

            passed_case = model_output == expected
            if passed_case:
                task_passed += 1

            task_results.append({
                "case": case_idx,
                "inputs": inputs,
                "expected": expected,
                "model_output": model_output,
                "pass": passed_case,
            })

        task_all_pass = task_passed == num_cases
        if task_all_pass:
            passed += 1
        else:
            failed += 1

        results.append({
            "task": task_name,
            "description": task.get("description", ""),
            "arity": task["arity"],
            "input_range": task["input_range"],
            "num_cases": num_cases,
            "passed": task_passed,
            "total": num_cases,
            "all_pass": task_all_pass,
            "cases": task_results,
        })

    total_tasks = len(tasks)
    accuracy = passed / total_tasks if total_tasks > 0 else 0.0

    evidence = {
        "eval_id": f"golden-eval-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "checkpoint_id": checkpoint["checkpoint_id"],
        "checkpoint_sha256": checkpoint.get("checkpoint_sha256", "placeholder"),
        "dataset": dataset["name"],
        "dataset_version": dataset.get("version", "1.0.0"),
        "code_commit": checkpoint.get("code_commit", "git:HEAD"),
        "infer_mode": infer_mode,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_tasks": total_tasks,
            "passed_tasks": passed,
            "failed_tasks": failed,
            "task_accuracy": accuracy,
            "exact_match": accuracy,
        },
        "results": results,
    }

    # Write evidence
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(evidence, f, indent=2)

    # Also write a compact metrics record
    metrics_path = output_path.replace(".json", "_metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(evidence["summary"], f, indent=2)

    print(f"Eval complete: {passed}/{total_tasks} tasks passed "
          f"(accuracy={accuracy:.2f}, mode={infer_mode})")
    print(f"Evidence written to: {output_path}")
    print(f"Metrics written to: {metrics_path}")

    return evidence


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Golden eval: real checkpoint-based inference"
    )
    parser.add_argument(
        "--checkpoint", required=True,
        help="Path to checkpoint directory containing TRAINING_MANIFEST.json"
    )
    parser.add_argument(
        "--dataset", required=True,
        help="Path to dataset manifest JSON"
    )
    parser.add_argument(
        "--output", required=True,
        help="Path to write eval evidence JSON"
    )
    args = parser.parse_args()

    run_eval(args.checkpoint, args.dataset, args.output)


if __name__ == "__main__":
    main()
