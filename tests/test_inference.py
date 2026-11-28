"""Independent exhaustive oracle, numerical edges, and validation checks."""
import itertools
import math
import random
from copy import deepcopy

import pytest
from starter import traffic_core as core
from starter.loader import load_hmm_config


@pytest.fixture
def model():
    return {"hidden_states": ["A", "B"], "observation_symbols": ["x", "y"],
            "initial_distribution": {"A": .6, "B": .4},
            "transition_matrix": {"A": {"A": .7, "B": .3}, "B": {"A": .2, "B": .8}},
            "emission_matrix": {"A": {"x": .9, "y": .1}, "B": {"x": .25, "y": .75}}}


def enumerate_joint(observations, model):
    """Exponential oracle deliberately independent from dynamic programming."""
    result = []
    for path in itertools.product(model["hidden_states"], repeat=len(observations)):
        probability = model["initial_distribution"][path[0]]
        for t, (state, observation) in enumerate(zip(path, observations)):
            probability *= model["emission_matrix"][state][observation]
            if t:
                probability *= model["transition_matrix"][path[t-1]][state]
        result.append((path, probability))
    return result


@pytest.mark.parametrize("observations", list(itertools.product(["x", "y"], repeat=4)))
def test_forward_viterbi_smoothing_against_exhaustive_oracle(model, observations):
    all_paths = enumerate_joint(observations, model)
    total = sum(p for _, p in all_paths)
    best_path, best_prob = max(all_paths, key=lambda item: item[1])
    path, log_joint = core.viterbi(observations, model)
    assert path == list(best_path)
    assert log_joint == pytest.approx(math.log(best_prob))
    assert core.sequence_log_likelihood(observations, model) == pytest.approx(math.log(total))
    assert log_joint <= core.sequence_log_likelihood(observations, model)
    filtered, smoothed = core.forward(observations, model), core.smooth(observations, model)
    for t in range(len(observations)):
        prefix = enumerate_joint(observations[:t+1], model)
        prefix_total = sum(p for _, p in prefix)
        for state in model["hidden_states"]:
            assert filtered[t][state] == pytest.approx(sum(p for path, p in prefix if path[t] == state)/prefix_total)
            assert smoothed[t][state] == pytest.approx(sum(p for path, p in all_paths if path[t] == state)/total)
    assert smoothed[-1] == pytest.approx(filtered[-1])
    beta = core.backward(observations, model)
    assert beta[-1] == {"A": 1.0, "B": 1.0}
    for alpha, message in zip(filtered, beta):
        assert sum(alpha[s] * message[s] for s in alpha) == pytest.approx(1)


def test_random_models_agree_with_oracle(model):
    rng = random.Random(328)
    for _ in range(20):
        config = deepcopy(model)
        for row in [config["initial_distribution"], *config["transition_matrix"].values(),
                    *config["emission_matrix"].values()]:
            p = rng.random()
            first, second = row
            row[first], row[second] = p, 1-p
        observations = [rng.choice(["x", "y"]) for _ in range(6)]
        path, log_joint = core.viterbi(observations, config)
        _, probability = max(enumerate_joint(observations, config), key=lambda item: item[1])
        assert math.exp(log_joint) == pytest.approx(probability)


def test_empty_input(model):
    assert core.forward([], model) == []
    assert core.backward([], model) == []
    assert core.smooth([], model) == []
    assert core.viterbi([], model) == ([], 0.0)
    assert core.sequence_log_likelihood([], model) == 0.0
    assert core.viterbi_probability([], model) == ([], 1.0)


def test_single_observation(model):
    result = core.forward(["x"], model)
    assert result[0]["A"] == pytest.approx(.54/.64)
    assert core.viterbi(["x"], model) == (["A"], pytest.approx(math.log(.54)))


def test_zero_probabilities_and_impossible_evidence(model):
    model["initial_distribution"] = {"A": 1.0, "B": 0.0}
    model["transition_matrix"]["A"] = {"A": 1.0, "B": 0.0}
    model["emission_matrix"]["A"] = {"x": 1.0, "y": 0.0}
    assert core.forward(["x"]*5, model) == [{"A": 1., "B": 0.}]*5
    assert core.viterbi(["x"]*5, model) == (["A"]*5, 0.)
    for fn in (core.forward, core.backward, core.smooth, core.viterbi, core.sequence_log_likelihood):
        with pytest.raises(ValueError, match="[Ii]mpossible"):
            fn(["x", "y"], model)


def test_tie_breaking_is_deterministic(model):
    model["initial_distribution"] = {"A": .5, "B": .5}
    model["transition_matrix"] = {s: {"A": .5, "B": .5} for s in ["A", "B"]}
    model["emission_matrix"] = {s: {"x": .5, "y": .5} for s in ["A", "B"]}
    assert core.viterbi(["x"]*3, model)[0] == ["A"]*3


def test_long_stream_is_finite_and_normalized():
    config = core.with_noise(load_hmm_config(), .3)
    observations = ["LOW", "HIGH", "MEDIUM"] * 4000
    beliefs = core.forward(observations, config)
    path, log_joint = core.viterbi(observations, config)
    assert len(path) == len(beliefs) == 12000
    assert all(sum(row.values()) == pytest.approx(1) for row in beliefs)
    assert math.isfinite(log_joint)
    assert core.viterbi_probability(observations, config)[1] == 0  # wrapper can underflow


@pytest.mark.parametrize("bad", ["UNKNOWN", "low", None, 3])
def test_unknown_observations(model, bad):
    with pytest.raises(ValueError, match="Unknown observation"):
        core.forward([bad], model)


def test_string_is_not_a_sequence_of_labels(model):
    for fn in (core.forward, core.viterbi, core.smooth):
        with pytest.raises(ValueError):
            fn("xy", model)


@pytest.mark.parametrize("bad", [-.1, 1.1, math.nan, math.inf, True, "0.3"])
def test_bad_noise(bad):
    with pytest.raises(ValueError):
        core.with_noise(load_hmm_config(), bad)


@pytest.mark.parametrize("bad", [-.1, 1.1, math.nan, math.inf, True])
def test_bad_probability(model, bad):
    model["initial_distribution"]["A"] = bad
    with pytest.raises(ValueError):
        core.forward(["x"], model)


def test_bad_schema_and_nonstochastic_rows(model):
    for field in ("initial_distribution", "transition_matrix", "emission_matrix", "hidden_states", "observation_symbols"):
        bad = deepcopy(model)
        del bad[field]
        with pytest.raises(ValueError):
            core.forward(["x"], bad)
    model["transition_matrix"]["A"]["A"] = .5
    with pytest.raises(ValueError, match="sum to 1"):
        core.viterbi(["x"], model)


def test_noise_rule_and_no_mutation():
    original = load_hmm_config()
    copy = deepcopy(original)
    config = core.with_noise(original, .3)
    assert original == copy
    assert config["emission_matrix"]["LOW"]["LOW"] == pytest.approx(.73)
    uniform = core.with_noise(original, 1)
    assert all(p == pytest.approx(1/3) for row in uniform["emission_matrix"].values() for p in row.values())


def test_accuracy_contract():
    assert core.accuracy_against_ground_truth(["A","B"], ["A","A"]) == .5
    with pytest.raises(ValueError):
        core.accuracy_against_ground_truth([], [])
    with pytest.raises(ValueError):
        core.accuracy_against_ground_truth(["A"], [])


def test_causality(model):
    prefix = ["x", "y", "x"]
    assert core.forward(prefix, model) == core.forward(prefix + ["y"]*10, model)[:len(prefix)]
