"""Evaluation utilities; synthetic truth is used only after decoding."""
from __future__ import annotations

import math
from time import perf_counter
from starter.traffic_core import (accuracy_against_ground_truth, forward, smooth,
                                 sequence_log_likelihood, viterbi)


def marginal_labels(posteriors: list[dict]) -> list[str]:
    return [max(row, key=row.get) for row in posteriors]


def classification_metrics(prediction: list[str], truth: list[str], states: list[str]) -> dict:
    accuracy = accuracy_against_ground_truth(prediction, truth)
    lookup = {s: i for i, s in enumerate(states)}
    if any(s not in lookup for s in prediction + truth):
        raise ValueError("Metrics received a label outside the model alphabet")
    confusion = [[0] * len(states) for _ in states]
    for actual, predicted in zip(truth, prediction):
        confusion[lookup[actual]][lookup[predicted]] += 1
    per_class = {}
    for i, state in enumerate(states):
        tp = confusion[i][i]
        support = sum(confusion[i])
        predicted = sum(row[i] for row in confusion)
        precision = tp / predicted if predicted else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[state] = dict(precision=precision, recall=recall, f1=f1, support=support)
    changed = [t for t in range(1, len(truth)) if truth[t] != truth[t - 1]]
    changed_set = set(changed)
    steady = [t for t in range(len(truth)) if t not in changed_set]
    return {
        "accuracy": accuracy,
        "macro_f1": sum(row["f1"] for row in per_class.values()) / len(states),
        "confusion_matrix": confusion,
        "per_class": per_class,
        "transition_step_accuracy": (sum(prediction[t] == truth[t] for t in changed) / len(changed)
                                     if changed else None),
        "steady_step_accuracy": (sum(prediction[t] == truth[t] for t in steady) / len(steady)
                                 if steady else None),
        "true_switches": len(changed),
        "predicted_switches": sum(a != b for a, b in zip(prediction, prediction[1:])),
    }


def evaluate_sequence(rows: list[dict], config: dict, include_predictions: bool = True) -> dict:
    """Decode first, then score. Each algorithm receives only observation labels."""
    observations = [row["observation"] for row in rows]
    started = perf_counter()
    beliefs = forward(observations, config)
    filtered = marginal_labels(beliefs)
    forward_ms = (perf_counter() - started) * 1000
    started = perf_counter()
    path, log_joint = viterbi(observations, config)
    viterbi_ms = (perf_counter() - started) * 1000
    smoothed_beliefs = smooth(observations, config)
    majority = max(config["initial_distribution"], key=config["initial_distribution"].get)
    predictions = {
        "Observation": observations,
        "Prior mode": [majority] * len(observations),
        "Forward": filtered,
        "Viterbi": path,
        "Smoothed": marginal_labels(smoothed_beliefs),
    }
    truth = [row["hidden_state"] for row in rows]
    metrics = {name: classification_metrics(pred, truth, config["hidden_states"])
               for name, pred in predictions.items()}
    metrics["Forward"]["log_loss"] = -sum(math.log(max(row[s], 1e-300))
                                            for row, s in zip(beliefs, truth)) / len(truth)
    metrics["Forward"]["brier_score"] = sum(
        sum((row[s] - int(s == actual)) ** 2 for s in config["hidden_states"])
        for row, actual in zip(beliefs, truth)) / len(truth)
    metrics["Forward"]["runtime_ms"] = forward_ms
    metrics["Viterbi"]["runtime_ms"] = viterbi_ms
    result = {
        "length": len(rows), "sensor_error_rate": 1 - metrics["Observation"]["accuracy"],
        "true_state_counts": {s: truth.count(s) for s in config["hidden_states"]},
        "log_joint_viterbi": log_joint,
        "log_evidence": sequence_log_likelihood(observations, config),
        "metrics": metrics,
    }
    if include_predictions:
        result["predictions"] = predictions
        result["forward_posteriors"] = beliefs
        result["smoothed_posteriors"] = smoothed_beliefs
    return result
