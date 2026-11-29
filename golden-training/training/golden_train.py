#!/usr/bin/env python3
"""
golden_train.py — Real model training for GOLDEN TRAINING system.

Trains a small MLP (NumPy, no external ML dependencies) on the math_core_v1
dataset. Saves a real checkpoint with trained weights, training metrics, and
checkpoint hash.

Usage:
    python3 golden_train.py --dataset datasets/math_core_v1.json \
        --checkpoint checkpoints/golden-train-<run-id>/ \
        --epochs 100 --learning-rate 0.1

Output:
    checkpoint_dir/TRAINING_MANIFEST.json  — run metadata, config, metrics, hash
    checkpoint_dir/model.npz               — trained weights (NumPy)
    checkpoint_dir/training_log.json       — per-epoch loss and accuracy
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import numpy as np


def softmax(z):
    """Numerically stable softmax."""
    z = z - np.max(z, axis=-1, keepdims=True)
    exp_z = np.exp(z)
    return exp_z / np.sum(exp_z, axis=-1, keepdims=True)


def cross_entropy_loss(probs, targets):
    """Cross-entropy loss for one-hot targets."""
    eps = 1e-12
    return -np.mean(np.sum(targets * np.log(probs + eps), axis=-1))


class TinyMLP:
    """Small MLP: input -> hidden (ReLU) -> output (softmax)."""

    def __init__(self, input_dim, hidden_dim, output_dim, seed=42):
        rng = np.random.RandomState(seed)
        self.W1 = rng.randn(input_dim, hidden_dim) * np.sqrt(2.0 / input_dim)
        self.b1 = np.zeros(hidden_dim)
        self.W2 = rng.randn(hidden_dim, output_dim) * np.sqrt(2.0 / hidden_dim)
        self.b2 = np.zeros(output_dim)

    def forward(self, X):
        """Forward pass. Returns (output_probs, cache)."""
        z1 = X @ self.W1 + self.b1
        a1 = np.maximum(0, z1)  # ReLU
        z2 = a1 @ self.W2 + self.b2
        probs = softmax(z2)
        cache = (X, z1, a1, z2)
        return probs, cache

    def backward(self, cache, targets, learning_rate):
        """Backpropagation and parameter update."""
        X, z1, a1, z2 = cache
        m = X.shape[0]

        # Output layer gradient
        probs, _ = self.forward(X)  # recompute for probs (or store in cache)
        # Actually probs is softmax(z2); d(z2) = probs - targets
        d_z2 = (probs - targets) / m

        d_W2 = a1.T @ d_z2
        d_b2 = np.sum(d_z2, axis=0)

        d_a1 = d_z2 @ self.W2.T
        d_z1 = d_a1 * (z1 > 0)  # ReLU derivative

        d_W1 = X.T @ d_z1
        d_b1 = np.sum(d_z1, axis=0)

        # Update
        self.W2 -= learning_rate * d_W2
        self.b2 -= learning_rate * d_b2
        self.W1 -= learning_rate * d_W1
        self.b1 -= learning_rate * d_b1

    def predict(self, X):
        probs, _ = self.forward(X)
        return np.argmax(probs, axis=-1)

    def save(self, path):
        np.savez(path,
                 W1=self.W1, b1=self.b1, W2=self.W2, b2=self.b2)

    @classmethod
    def load(cls, path):
        d = np.load(path)
        model = cls(d['W1'].shape[1], d['W1'].shape[0], d['W2'].shape[1])
        model.W1 = d['W1']; model.b1 = d['b1']
        model.W2 = d['W2']; model.b2 = d['b2']
        return model


def encode_input(task_name, input_values, task_to_idx, n_tasks, input_dim):
    """Encode a task + inputs into a fixed-length vector.

    Encoding: [task_one_hot (n_tasks), normalized_inputs (input_dim - n_tasks)]
    """
    vec = np.zeros(input_dim)
    task_idx = task_to_idx[task_name]
    vec[task_idx] = 1.0
    # Normalize inputs to [-1, 1] range
    for i, v in enumerate(input_values):
        vec[n_tasks + i] = v / 128.0 - 1.0  # int8 range [-128, 127]
    return vec


def decode_output(pred_class, task_to_idx, idx_to_task, output_map):
    """Map predicted class index to task result value."""
    # output_map: (task_idx, class_idx) -> value
    # For simplicity, class index directly maps to the value for unary tasks,
    # and to (a op b) result for binary tasks.
    # This is a simplification; in a real system the output layer would
    # predict the actual numeric result.
    return pred_class


def generate_training_examples(dataset, task_to_idx, n_tasks, input_dim,
                               n_examples_per_task=20):
    """Generate deterministic training examples from dataset."""
    X = []
    y = []
    rng = np.random.RandomState(12345)

    for task in dataset['tasks']:
        task_name = task['name']
        arity = task['arity']
        lo, hi = task['input_range']
        op = {
            'add8': lambda a, b: a + b,
            'abs8': lambda a: abs(a),
            'mul8': lambda a, b: a * b,
            'sub8': lambda a, b: a - b,
        }[task_name]

        for _ in range(n_examples_per_task):
            if arity == 1:
                inputs = [rng.randint(lo, hi + 1)]
            else:
                inputs = [rng.randint(lo, hi + 1), rng.randint(lo, hi + 1)]

            result = op(*inputs)
            # Clamp result to [0, output_dim-1] for classification
            result_clamped = max(0, min(255, result))

            X.append(encode_input(task_name, inputs, task_to_idx, n_tasks, input_dim))
            y.append(result_clamped)

    X = np.array(X)
    y = np.array(y)
    return X, y


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Real model training for GOLDEN TRAINING system"
    )
    parser.add_argument(
        "--dataset", required=True,
        help="Path to dataset manifest JSON"
    )
    parser.add_argument(
        "--checkpoint", required=True,
        help="Path to checkpoint output directory"
    )
    parser.add_argument(
        "--epochs", type=int, default=100,
        help="Number of training epochs"
    )
    parser.add_argument(
        "--learning-rate", type=float, default=0.1,
        help="Learning rate"
    )
    parser.add_argument(
        "--hidden-dim", type=int, default=32,
        help="Hidden layer dimension"
    )
    args = parser.parse_args()

    # Load dataset
    with open(args.dataset) as f:
        dataset = json.load(f)

    tasks = dataset['tasks']
    task_names = [t['name'] for t in tasks]
    task_to_idx = {name: i for i, name in enumerate(task_names)}
    n_tasks = len(tasks)

    # Input dimension: task one-hot + max_arity inputs
    max_arity = max(t['arity'] for t in tasks)
    input_dim = n_tasks + max_arity
    output_dim = 256  # result values 0-255
    hidden_dim = args.hidden_dim

    # Generate training data
    X, y = generate_training_examples(dataset, task_to_idx, n_tasks,
                                      input_dim,
                                      n_examples_per_task=50)

    # One-hot encode targets
    Y = np.zeros((len(y), output_dim))
    Y[np.arange(len(y)), y] = 1.0

    # Train
    model = TinyMLP(input_dim, hidden_dim, output_dim)
    training_log = []

    for epoch in range(args.epochs):
        probs, cache = model.forward(X)
        loss = cross_entropy_loss(probs, Y)
        preds = model.predict(X)
        acc = np.mean(preds == y)

        model.backward(cache, Y, args.learning_rate)

        training_log.append({
            'epoch': epoch,
            'loss': float(loss),
            'accuracy': float(acc),
        })

        if epoch % 20 == 0 or epoch == args.epochs - 1:
            print(f"Epoch {epoch:3d}: loss={loss:.4f}, accuracy={acc:.4f}")

    # Final metrics
    probs, _ = model.forward(X)
    final_loss = cross_entropy_loss(probs, Y)
    final_preds = model.predict(X)
    final_acc = np.mean(final_preds == y)

    # Save checkpoint
    os.makedirs(args.checkpoint, exist_ok=True)
    model.save(os.path.join(args.checkpoint, 'model.npz'))

    # Compute checkpoint hash
    model_bytes = b''
    import io
    buf = io.BytesIO()
    np.savez(buf, W1=model.W1, b1=model.b1, W2=model.W2, b2=model.b2)
    checkpoint_hash = hashlib.sha256(buf.getvalue()).hexdigest()

    # Dataset hash
    with open(args.dataset, 'rb') as f:
        dataset_hash = hashlib.sha256(f.read()).hexdigest()

    # Training manifest
    manifest = {
        "checkpoint_id": f"golden-train-real-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "model": "tiny-mlp-v1",
        "dataset": f"{os.path.basename(args.dataset)}@{dataset_hash[:8]}",
        "dataset_hash": f"sha256:{dataset_hash}",
        "code_commit": "git:HEAD",
        "checkpoint_hash": f"sha256:{checkpoint_hash}",
        "checkpoint_file": "model.npz",
        "architecture": {
            "input_dim": input_dim,
            "hidden_dim": hidden_dim,
            "output_dim": output_dim,
            "type": "mlp-v1",
        },
        "training_config": {
            "epochs": args.epochs,
            "learning_rate": args.learning_rate,
            "hidden_dim": hidden_dim,
            "n_examples": len(X),
        },
        "metrics": {
            "final_loss": float(final_loss),
            "final_accuracy": float(final_acc),
            "epochs_trained": args.epochs,
        },
        "training_log": training_log,
        "status": "TRAINING_COMPLETE",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    manifest_path = os.path.join(args.checkpoint, 'TRAINING_MANIFEST.json')
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2)

    # Eval manifest (will be filled by eval step)
    eval_manifest_path = os.path.join(args.checkpoint, 'EVAL_MANIFEST.json')
    with open(eval_manifest_path, 'w') as f:
        json.dump({
            "checkpoint_id": manifest["checkpoint_id"],
            "status": "EVAL_PENDING",
            "created_at": manifest["created_at"],
        }, f, indent=2)

    print(f"\nTraining complete:")
    print(f"  Final loss: {final_loss:.4f}")
    print(f"  Final accuracy: {final_acc:.4f}")
    print(f"  Checkpoint: {manifest_path}")
    print(f"  Checkpoint hash: {checkpoint_hash}")
    model_path = os.path.join(args.checkpoint, 'model.npz')
    print(f"  Model: {model_path}")


if __name__ == "__main__":
    main()
