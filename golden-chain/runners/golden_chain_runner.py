#!/usr/bin/env python3
"""
golden_chain_runner.py — End-to-end chain: train -> eval -> evidence -> register.

Chain contract:

    TRAIN -> CHECKPOINT -> EVAL -> EVIDENCE -> REGISTER -> RELEASE

Each step records: input hash, command, output hash, status, duration, logs.
Failure at any step stops the chain.

Usage:
    python3 golden_chain_runner.py \
        --dataset golden-training/datasets/math_core_v1.json \
        --run-id golden-train-2026-11-30-001
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone


def sha256_file(path: str) -> str:
    """Compute SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def sha256_dir(path: str) -> str:
    """Compute SHA-256 of all files in a directory (sorted)."""
    h = hashlib.sha256()
    for root, _, files in os.walk(path):
        for fname in sorted(files):
            fpath = os.path.join(root, fname)
            rel = os.path.relpath(fpath, path)
            h.update(rel.encode())
            h.update(sha256_file(fpath).encode())
    return f"sha256:{h.hexdigest()}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_chain(dataset_path: str, run_id: str) -> dict:
    """Run the full golden chain."""
    chain_dir = "golden-chain"
    training_dir = "golden-training"
    checkpoint_dir = os.path.join(training_dir, "checkpoints", run_id)
    evidence_dir = os.path.join(chain_dir, "evidence")
    registry_dir = os.path.join(chain_dir, "registry")

    os.makedirs(checkpoint_dir, exist_ok=True)
    os.makedirs(evidence_dir, exist_ok=True)
    os.makedirs(registry_dir, exist_ok=True)

    chain_evidence = {
        "chain_id": f"golden-chain-{run_id}",
        "run_id": run_id,
        "dataset": dataset_path,
        "started_at": now_iso(),
        "steps": [],
        "status": "RUNNING",
    }

    def record_step(name: str, command: list, input_hash: str,
                    output_hash: str, status: str, duration_ms: int,
                    logs: str, error: str = None) -> dict:
        return {
            "name": name,
            "command": " ".join(command) if isinstance(command, list) else command,
            "input_hash": input_hash,
            "output_hash": output_hash,
            "status": status,
            "duration_ms": duration_ms,
            "logs": logs,
            "error": error,
            "timestamp": now_iso(),
        }

    # ---- Step 1: TRAIN ----
    t0 = time.time()
    train_logs = ""
    train_status = "PASS"
    train_error = None

    # Real training: call golden_train.py
    try:
        result = subprocess.run(
            ["python3", "golden-training/training/golden_train.py",
             "--dataset", dataset_path,
             "--checkpoint", checkpoint_dir,
             "--epochs", "100",
             "--learning-rate", "0.1"],
            capture_output=True, text=True, timeout=300,
        )
        train_logs = result.stdout + result.stderr
        if result.returncode != 0:
            train_status = "FAIL"
            train_error = f"Exit code {result.returncode}"
        else:
            train_status = "PASS"
    except Exception as e:
        train_status = "FAIL"
        train_error = str(e)
        train_logs = str(e)

    manifest_path = os.path.join(checkpoint_dir, "TRAINING_MANIFEST.json")
    t1 = time.time()
    step_train = record_step(
        "train",
        ["python3", "golden-training/training/golden_train.py",
         "--dataset", dataset_path,
         "--checkpoint", checkpoint_dir,
         "--epochs", "100",
         "--learning-rate", "0.1"],
        sha256_file(dataset_path),
        sha256_file(manifest_path) if os.path.exists(manifest_path) else "sha256:none",
        train_status,
        int((t1 - t0) * 1000),
        train_logs,
        train_error,
    )
    chain_evidence["steps"].append(step_train)

    if train_status == "FAIL":
        chain_evidence["status"] = "FAILED"
        chain_evidence["finished_at"] = now_iso()
        _write_chain_evidence(chain_evidence, evidence_dir)
        print(f"Chain failed at TRAIN: {train_error}")
        return chain_evidence

    # ---- Step 2: EVAL ----
    t0 = time.time()
    eval_logs = ""
    eval_status = "PASS"
    eval_error = None
    eval_output_path = os.path.join(evidence_dir, f"eval_{run_id}.json")

    try:
        result = subprocess.run(
            ["python3", "golden-training/eval/golden_eval.py",
             "--checkpoint", checkpoint_dir,
             "--dataset", dataset_path,
             "--output", eval_output_path],
            capture_output=True, text=True, timeout=60,
        )
        eval_logs = result.stdout + result.stderr
        if result.returncode != 0:
            eval_status = "FAIL"
            eval_error = f"Exit code {result.returncode}"
        else:
            eval_status = "PASS"
    except Exception as e:
        eval_status = "FAIL"
        eval_error = str(e)
        eval_logs = str(e)

    t1 = time.time()
    step_eval = record_step(
        "eval",
        ["python3", "golden-training/eval/golden_eval.py",
         "--checkpoint", checkpoint_dir,
         "--dataset", dataset_path,
         "--output", eval_output_path],
        sha256_file(os.path.join(checkpoint_dir, "TRAINING_MANIFEST.json")),
        sha256_file(eval_output_path) if os.path.exists(eval_output_path) else "sha256:none",
        eval_status,
        int((t1 - t0) * 1000),
        eval_logs,
        eval_error,
    )
    chain_evidence["steps"].append(step_eval)

    if eval_status == "FAIL":
        chain_evidence["status"] = "FAILED"
        chain_evidence["finished_at"] = now_iso()
        _write_chain_evidence(chain_evidence, evidence_dir)
        print(f"Chain failed at EVAL: {eval_error}")
        return chain_evidence

    # ---- Step 3: EVIDENCE ----
    t0 = time.time()
    evidence_logs = ""
    evidence_status = "PASS"
    evidence_error = None

    try:
        # Write chain evidence ledger
        chain_evidence_path = os.path.join(evidence_dir, f"chain_{run_id}.json")
        with open(chain_evidence_path, "w") as f:
            json.dump(chain_evidence, f, indent=2)
        evidence_logs = f"Chain evidence written to {chain_evidence_path}"
        evidence_status = "PASS"
    except Exception as e:
        evidence_status = "FAIL"
        evidence_error = str(e)
        evidence_logs = str(e)

    t1 = time.time()
    step_evidence = record_step(
        "evidence",
        ["python3", "golden_chain_runner.py"],
        sha256_file(eval_output_path),
        sha256_file(chain_evidence_path) if os.path.exists(chain_evidence_path) else "sha256:none",
        evidence_status,
        int((t1 - t0) * 1000),
        evidence_logs,
        evidence_error,
    )
    chain_evidence["steps"].append(step_evidence)

    if evidence_status == "FAIL":
        chain_evidence["status"] = "FAILED"
        chain_evidence["finished_at"] = now_iso()
        _write_chain_evidence(chain_evidence, evidence_dir)
        print(f"Chain failed at EVIDENCE: {evidence_error}")
        return chain_evidence

    # ---- Step 4: REGISTER ----
    t0 = time.time()
    register_logs = ""
    register_status = "PASS"
    register_error = None

    try:
        registry_path = os.path.join(registry_dir, "checkpoints.json")
        registry = {"checkpoints": {}}
        if os.path.exists(registry_path):
            with open(registry_path) as f:
                loaded = json.load(f)
                if "checkpoints" in loaded:
                    registry = loaded

        eval_manifest = {}
        if os.path.exists(eval_output_path):
            with open(eval_output_path) as f:
                eval_data = json.load(f)
                eval_manifest = eval_data.get("summary", {})

        registry["checkpoints"][run_id] = {
            "path": f"checkpoints/{run_id}/",
            "manifest_hash": sha256_file(os.path.join(checkpoint_dir, "TRAINING_MANIFEST.json")),
            "eval_hash": sha256_file(eval_output_path),
            "status": "REGISTERED",
            "created_at": now_iso(),
            "metrics": eval_manifest,
        }

        with open(registry_path, "w") as f:
            json.dump(registry, f, indent=2)
        registry_hash = sha256_file(registry_path)
        register_logs = f"Checkpoint {run_id} registered in {registry_path}"
        register_status = "PASS"
    except Exception as e:
        register_status = "FAIL"
        register_error = str(e)
        register_logs = str(e)
        registry_hash = "sha256:none"

    t1 = time.time()
    step_register = record_step(
        "register",
        ["python3", "golden_chain_runner.py"],
        sha256_file(eval_output_path),
        registry_hash,
        register_status,
        int((t1 - t0) * 1000),
        register_logs,
        register_error,
    )
    chain_evidence["steps"].append(step_register)

    if register_status == "FAIL":
        chain_evidence["status"] = "FAILED"
        chain_evidence["finished_at"] = now_iso()
        _write_chain_evidence(chain_evidence, evidence_dir)
        print(f"Chain failed at REGISTER: {register_error}")
        return chain_evidence

    # ---- Step 5: RELEASE ----
    t0 = time.time()
    release_logs = ""
    release_status = "PASS"
    release_error = None

    try:
        chain_evidence["status"] = "RELEASED"
        chain_evidence["finished_at"] = now_iso()
        _write_chain_evidence(chain_evidence, evidence_dir)
        release_logs = f"Chain {run_id} released successfully"
        release_status = "PASS"
    except Exception as e:
        release_status = "FAIL"
        release_error = str(e)
        release_logs = str(e)

    t1 = time.time()
    step_release = record_step(
        "release",
        ["python3", "golden_chain_runner.py"],
        sha256_file(os.path.join(registry_dir, "checkpoints.json")),
        sha256_file(os.path.join(evidence_dir, f"chain_{run_id}.json")),
        release_status,
        int((t1 - t0) * 1000),
        release_logs,
        release_error,
    )
    chain_evidence["steps"].append(step_release)

    print(f"Chain complete: {run_id} — status: {chain_evidence['status']}")
    return chain_evidence


def _write_chain_evidence(evidence: dict, evidence_dir: str) -> None:
    os.makedirs(evidence_dir, exist_ok=True)
    run_id = evidence["run_id"]
    path = os.path.join(evidence_dir, f"chain_{run_id}.json")
    with open(path, "w") as f:
        json.dump(evidence, f, indent=2)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Golden chain runner: train -> eval -> evidence -> register"
    )
    parser.add_argument(
        "--dataset", required=True,
        help="Path to dataset manifest JSON"
    )
    parser.add_argument(
        "--run-id", required=True,
        help="Unique run identifier for this chain execution"
    )
    args = parser.parse_args()

    result = run_chain(args.dataset, args.run_id)
    sys.exit(0 if result["status"] == "RELEASED" else 1)


if __name__ == "__main__":
    main()
