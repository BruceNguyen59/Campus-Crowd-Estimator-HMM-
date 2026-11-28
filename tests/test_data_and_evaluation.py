import hashlib
from copy import deepcopy

import pytest
from starter import loader, traffic_core
from starter.evaluation import evaluate_sequence
from scripts.generate_sequence import generate_sequence, write_csv


def test_input_checksums_unchanged():
    for line in (loader.DATA_DIR / "SHA256SUMS.verified").read_text().splitlines():
        digest, filename = line.split()
        assert hashlib.sha256((loader.DATA_DIR / filename.lstrip("*")).read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("noise", [.05,.15,.30])
def test_generation_preserves_committed_csv_bytes(tmp_path, noise):
    filename = loader.NOISE_LEVEL_FILES[noise]
    target = tmp_path / filename
    write_csv(generate_sequence(200,42,noise), target)
    assert target.read_bytes() == (loader.DATA_DIR / filename).read_bytes()


def test_same_hidden_process_across_noise():
    assert [r["hidden_state"] for r in loader.load_sequence(.05)] == [r["hidden_state"] for r in loader.load_sequence(.30)]


def test_no_truth_leakage_in_decoding():
    config = traffic_core.with_noise(loader.load_hmm_config(),.3)
    rows = loader.load_sequence(.3)
    changed = deepcopy(rows)
    for row in changed:
        row["hidden_state"] = "HIGH"
    a,b = evaluate_sequence(rows,config), evaluate_sequence(changed,config)
    assert a["predictions"] == b["predictions"]
    assert a["forward_posteriors"] == b["forward_posteriors"]


def test_all_scenarios_and_constructed_stress_cases():
    for scenario in loader.load_scenarios():
        rows = loader.load_scenario(scenario["id"])
        assert len(rows) == scenario["generator"]["length"]
        result = evaluate_sequence(rows, traffic_core.with_noise(loader.load_hmm_config(), scenario["generator"]["noise_level"]))
        assert 0 <= result["metrics"]["Viterbi"]["accuracy"] <= 1
    for case in loader.supplementary_stress_cases().values():
        assert case["rows"]


def test_observation_only_csv():
    assert loader.parse_sequence("observation\nLOW\nHIGH\n") == [
        {"step":0,"observation":"LOW"}, {"step":1,"observation":"HIGH"}]
    assert loader.parse_sequence("\ufeffstep,observation,hidden_state\n8,LOW,HIGH\n")[0]["step"] == 8


@pytest.mark.parametrize("text", ["", "foo\nLOW\n", "observation\nwrong\n", "observation\n", "step,observation\n-1,LOW\n", "step,observation\na,LOW\n", "step,observation\n1,LOW\n1,HIGH\n", "observation,hidden_state\nLOW,\n", "observation\nLOW,EXTRA\n", "observation,observation\nLOW,LOW\n"])
def test_bad_csv(text):
    with pytest.raises(ValueError):
        loader.parse_sequence(text)


def test_csv_row_limit():
    with pytest.raises(ValueError):
        loader.parse_sequence("observation\nLOW\nHIGH\n", max_rows=1)
