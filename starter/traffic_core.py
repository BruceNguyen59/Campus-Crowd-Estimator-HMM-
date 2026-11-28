"""Discrete HMM inference from first principles using Python's standard library.

A rows are source states. B rows are hidden states. Inference reads observations
only. viterbi returns JOINT LOG probability (README requirement); the explicit
viterbi_probability wrapper supports the original starter's probability wording.
"""
from __future__ import annotations

import math
from copy import deepcopy
from numbers import Real
from typing import Dict, List, Sequence, Tuple


def _distribution(row: dict, keys: Sequence[str], name: str) -> None:
    if not isinstance(row, dict) or set(row) != set(keys):
        raise ValueError(f"{name} must have exactly these labels: {list(keys)}")
    if any(isinstance(v, bool) or not isinstance(v, Real) or not math.isfinite(v)
           or v < 0 or v > 1 for v in row.values()):
        raise ValueError(f"{name} must contain finite probabilities in [0, 1]")
    if not math.isclose(math.fsum(row.values()), 1.0, rel_tol=0, abs_tol=1e-9):
        raise ValueError(f"{name} must sum to 1")


def validate_config(config: dict) -> None:
    """Reject malformed, negative, non-finite, or non-stochastic models."""
    if not isinstance(config, dict):
        raise ValueError("HMM configuration must be a dictionary")
    for name in ("hidden_states", "observation_symbols"):
        labels = config.get(name)
        if not isinstance(labels, (list, tuple)) or not labels or any(
            not isinstance(s, str) or not s for s in labels
        ) or len(set(labels)) != len(labels):
            raise ValueError(f"{name} must contain unique, nonempty string labels")
    states, symbols = config["hidden_states"], config["observation_symbols"]
    _distribution(config.get("initial_distribution"), states, "initial_distribution")
    emission_key = "emission_matrix" if "emission_matrix" in config else "base_emission_matrix"
    for name, columns in (("transition_matrix", states), (emission_key, symbols)):
        matrix = config.get(name)
        if not isinstance(matrix, dict) or set(matrix) != set(states):
            raise ValueError(f"{name} must have exactly one row per hidden state")
        for state in states:
            _distribution(matrix[state], columns, f"{name}[{state}]")


def with_noise(config: dict, noise_level: float) -> dict:
    """Copy config and blend emissions as (1-noise)*B_base + noise/M.

    Noise is a mixing weight, not the probability of a wrong observation.
    """
    if isinstance(noise_level, bool) or not isinstance(noise_level, Real) or not (
        math.isfinite(noise_level) and 0 <= noise_level <= 1
    ):
        raise ValueError("noise_level must be finite and in [0, 1]")
    validate_config(config)
    states, symbols = config["hidden_states"], config["observation_symbols"]
    base = config.get("base_emission_matrix")
    if not isinstance(base, dict) or set(base) != set(states):
        raise ValueError("base_emission_matrix is required to adjust noise")
    for state in states:
        _distribution(base[state], symbols, f"base_emission_matrix[{state}]")
    result = deepcopy(config)
    result["emission_matrix"] = {
        s: {o: (1 - noise_level) * base[s][o] + noise_level / len(symbols)
            for o in symbols} for s in states
    }
    result["noise_level"] = float(noise_level)
    return result


def _model(observations: Sequence[str], config: dict):
    validate_config(config)
    if isinstance(observations, (str, bytes)):
        raise ValueError("observations must be a sequence of labels, not a string")
    observations = list(observations)
    symbols = config["observation_symbols"]
    for t, observation in enumerate(observations):
        if observation not in symbols:
            raise ValueError(f"Unknown observation at step {t}: {observation!r}")
    states = config["hidden_states"]
    pi = [config["initial_distribution"][s] for s in states]
    a = [[config["transition_matrix"][s][r] for r in states] for s in states]
    b = config.get("emission_matrix", config.get("base_emission_matrix"))
    emissions = [[b[s][o] for s in states] for o in observations]
    return states, pi, a, emissions


def _forward_scaled(observations: Sequence[str], config: dict):
    states, pi, a, emissions = _model(observations, config)
    alpha, scales = [], []
    for t, emission in enumerate(emissions):
        predicted = pi if t == 0 else [
            math.fsum(alpha[-1][i] * a[i][j] for i in range(len(states)))
            for j in range(len(states))
        ]
        row = [predicted[j] * emission[j] for j in range(len(states))]
        scale = math.fsum(row)
        if scale <= 0:
            raise ValueError(f"Impossible observation prefix ending at step {t}")
        alpha.append([v / scale for v in row])
        scales.append(scale)
    return states, a, emissions, alpha, scales


def forward(observations: Sequence[str], hmm_config: dict) -> List[Dict[str, float]]:
    """P(X_t | y_1:t), normalized each step. Empty input returns [].

    Runtime O(T*N^2), output memory O(T*N). Impossible evidence raises ValueError.
    """
    states, _, _, alpha, _ = _forward_scaled(observations, hmm_config)
    return [dict(zip(states, row)) for row in alpha]


def sequence_log_likelihood(observations: Sequence[str], hmm_config: dict) -> float:
    """log P(y_1:T) = sum_t log(scale_t). Empty evidence has log mass 0."""
    *_, scales = _forward_scaled(observations, hmm_config)
    return math.fsum(math.log(c) for c in scales)


def backward(observations: Sequence[str], hmm_config: dict) -> List[Dict[str, float]]:
    """Scaled backward messages, NOT posterior distributions.

    beta_T=1. beta_t(i)=sum_j A_ij*B_j(y_(t+1))*beta_(t+1)(j)/c_(t+1).
    Entries need not sum to one. Use smooth for normalized posterior estimates.
    """
    states, a, emissions, alpha, scales = _forward_scaled(observations, hmm_config)
    beta = [[1.0] * len(states) for _ in alpha]
    for t in range(len(alpha) - 2, -1, -1):
        beta[t] = [math.fsum(a[i][j] * emissions[t + 1][j] * beta[t + 1][j]
                              for j in range(len(states))) / scales[t + 1]
                   for i in range(len(states))]
    return [dict(zip(states, row)) for row in beta]


def smooth(observations: Sequence[str], hmm_config: dict) -> List[Dict[str, float]]:
    """P(X_t | y_1:T). Uses future observations, so this is offline smoothing."""
    if not isinstance(observations, (str, bytes)):
        observations = list(observations)
    alpha, beta = forward(observations, hmm_config), backward(observations, hmm_config)
    result = []
    for a_row, b_row in zip(alpha, beta):
        row = {s: a_row[s] * b_row[s] for s in a_row}
        normalizer = math.fsum(row.values())
        result.append({s: p / normalizer for s, p in row.items()})
    return result


def _log(value: float) -> float:
    return math.log(value) if value > 0 else -math.inf


def viterbi(observations: Sequence[str], hmm_config: dict) -> Tuple[List[str], float]:
    """(Optimal joint path, log P(path, observations)), via log-space DP.

    Ties choose the first config state. Empty input: ([], 0.0). Impossible
    evidence raises ValueError. Runtime O(T*N^2), backpointers O(T*N).
    """
    states, pi, a, emissions = _model(observations, hmm_config)
    if not emissions:
        return [], 0.0
    log_a = [[_log(p) for p in row] for row in a]
    delta = [_log(pi[j]) + _log(emissions[0][j]) for j in range(len(states))]
    pointers = []
    for emission in emissions[1:]:
        row, back = [], []
        for j in range(len(states)):
            candidates = [delta[i] + log_a[i][j] for i in range(len(states))]
            best = max(range(len(states)), key=candidates.__getitem__)
            back.append(best)
            row.append(candidates[best] + _log(emission[j]))
        delta = row
        pointers.append(back)
    last = max(range(len(states)), key=delta.__getitem__)
    score = delta[last]
    if score == -math.inf:
        raise ValueError("Impossible observation sequence: no path has positive probability")
    indices = [last]
    for back in reversed(pointers):
        indices.append(back[indices[-1]])
    return [states[j] for j in reversed(indices)], score


def viterbi_probability(observations: Sequence[str], hmm_config: dict) -> Tuple[List[str], float]:
    """Compatibility wrapper returning joint probability (can underflow to 0)."""
    path, log_probability = viterbi(observations, hmm_config)
    return path, math.exp(log_probability)


def accuracy_against_ground_truth(estimated_states: Sequence[str], true_states: Sequence[str]) -> float:
    """Matching fraction. Reject unequal lengths and undefined empty accuracy."""
    if len(estimated_states) != len(true_states):
        raise ValueError("Estimated and true sequences must have equal lengths")
    if len(true_states) == 0:
        raise ValueError("Accuracy is undefined for empty sequences")
    return sum(a == b for a, b in zip(estimated_states, true_states)) / len(true_states)
