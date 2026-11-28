"""Reproduce mandatory noise experiments, fixture audit, and extended evaluation.

Run: python experiment.py --seeds 100
All inputs are synthetic. No ground-truth labels enter an inference function.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from scripts.generate_sequence import generate_sequence, write_csv
from starter import loader
from starter.evaluation import evaluate_sequence
from starter.traffic_core import with_noise

ROOT = Path(__file__).resolve().parent
METHODS = ["Observation", "Prior mode", "Forward", "Viterbi", "Smoothed"]
COLORS = {"Observation": "#8993a4", "Prior mode": "#b8b9bd", "Forward": "#16897a",
          "Viterbi": "#285bba", "Smoothed": "#a1519c"}


def save_csv(path: Path, rows: list[dict]):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def flatten_metrics(label: str, noise: float, result: dict) -> list[dict]:
    return [dict(dataset=label, noise_weight=noise, method=method, length=result["length"],
                 observed_sensor_error=result["sensor_error_rate"],
                 **{k: result["metrics"][method][k] for k in
                    ("accuracy", "macro_f1", "transition_step_accuracy", "steady_step_accuracy",
                     "true_switches", "predicted_switches")}) for method in METHODS]


def save_predictions(path: Path, rows: list[dict], result: dict):
    records = []
    for t, row in enumerate(rows):
        record = dict(row)
        record.update({name: pred[t] for name, pred in result["predictions"].items()})
        record.update({f"P_{state}": p for state, p in result["forward_posteriors"][t].items()})
        records.append(record)
    save_csv(path, records)


def save_plot(fig, folder, name):
    fig.savefig(folder / f"{name}.png", dpi=180, bbox_inches="tight")
    fig.savefig(folder / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def bootstrap_mean_ci(values: list[float], rng) -> tuple[float, float, float]:
    values = np.asarray(values)
    samples = rng.choice(values, size=(2000, len(values)), replace=True).mean(axis=1)
    return float(values.mean()), float(np.quantile(samples, .025)), float(np.quantile(samples, .975))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=100, help="Additional paired runs, seeds 1000 onward")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    args = parser.parse_args(argv)
    if args.seeds < 2:
        parser.error("--seeds must be at least 2 for uncertainty estimates")
    output = args.output.resolve()
    plots, predictions = output / "plots", output / "predictions"
    plots.mkdir(parents=True, exist_ok=True)
    predictions.mkdir(parents=True, exist_ok=True)
    config = loader.load_hmm_config()
    states = config["hidden_states"]
    levels = [.05, .15, .30]
    committed, metrics_rows, truths = {}, [], []
    for noise in levels:
        rows = loader.load_sequence(noise)
        truths.append([row["hidden_state"] for row in rows])
        result = evaluate_sequence(rows, with_noise(config, noise))
        committed[str(noise)] = result
        metrics_rows += flatten_metrics(f"committed_seed42_noise{noise}", noise, result)
        save_predictions(predictions / f"committed_noise{int(noise*100):02d}.csv", rows, result)
    assert truths[0] == truths[1] == truths[2], "Controlled experiment must preserve truth"
    save_csv(output / "noise_metrics.csv", metrics_rows)

    fixtures, scenario_rows, audits = {}, [], []
    fixture_dir = output / "scenario_inputs"
    fixture_dir.mkdir(exist_ok=True)
    for scenario in loader.load_scenarios():
        name, spec = scenario["id"], scenario["generator"]
        rows = loader.load_scenario(name)
        result = evaluate_sequence(rows, with_noise(config, spec["noise_level"]))
        fixtures[name] = result
        scenario_rows += flatten_metrics(name, spec["noise_level"], result)
        audits.append(dict(scenario=name, **spec,
                           low_fraction=result["true_state_counts"]["LOW"] / len(rows),
                           true_switches=result["metrics"]["Observation"]["true_switches"],
                           observed_sensor_error=result["sensor_error_rate"]))
        write_csv(rows, fixture_dir / f"{name}.csv")
        save_predictions(predictions / f"{name}.csv", rows, result)
    save_csv(output / "scenario_metrics.csv", scenario_rows)
    save_csv(output / "scenario_audit.csv", audits)
    extended = {}
    for name, case in loader.supplementary_stress_cases().items():
        result = evaluate_sequence(case["rows"], with_noise(config, case["noise_level"]))
        extended[name] = result
        write_csv(case["rows"], fixture_dir / f"{name}.csv")
        save_predictions(predictions / f"{name}.csv", case["rows"], result)

    # Independent sequences; the same seed preserves hidden states across noise levels.
    runs = []
    for seed in range(1000, 1000 + args.seeds):
        for noise in levels:
            rows = generate_sequence(200, seed, noise)
            result = evaluate_sequence(rows, with_noise(config, noise), include_predictions=False)
            for method in METHODS:
                runs.append(dict(seed=seed, noise_weight=noise, method=method,
                                 accuracy=result["metrics"][method]["accuracy"],
                                 macro_f1=result["metrics"][method]["macro_f1"]))
    save_csv(output / "multiseed_runs.csv", runs)
    rng = np.random.default_rng(20261128)
    summary = []
    for noise in levels:
        for method in METHODS:
            chosen = [r for r in runs if r["noise_weight"] == noise and r["method"] == method]
            mean, low, high = bootstrap_mean_ci([r["accuracy"] for r in chosen], rng)
            summary.append(dict(noise_weight=noise, method=method, n_sequences=args.seeds,
                                mean_accuracy=mean, ci95_low=low, ci95_high=high,
                                mean_macro_f1=float(np.mean([r["macro_f1"] for r in chosen]))))
    save_csv(output / "multiseed_summary.csv", summary)
    paired = []
    for noise in levels:
        baseline = {r["seed"]: r["accuracy"] for r in runs
                    if r["noise_weight"] == noise and r["method"] == "Observation"}
        for method in ("Forward", "Viterbi", "Smoothed"):
            differences = [r["accuracy"] - baseline[r["seed"]] for r in runs
                           if r["noise_weight"] == noise and r["method"] == method]
            mean, low, high = bootstrap_mean_ci(differences, rng)
            paired.append(dict(noise_weight=noise, method=method,
                               mean_gain=mean, ci95_low=low, ci95_high=high))
    save_csv(output / "paired_gains.csv", paired)

    # Known-noise decoding compared with a deliberately incorrect noise assumption.
    mismatch = []
    for actual in levels:
        rows = loader.load_sequence(actual)
        for assumed in [0.0, .05, .15, .30, 1.0]:
            result = evaluate_sequence(rows, with_noise(config, assumed), include_predictions=False)
            mismatch.append(dict(actual_noise=actual, assumed_noise=assumed,
                                 forward_accuracy=result["metrics"]["Forward"]["accuracy"],
                                 viterbi_accuracy=result["metrics"]["Viterbi"]["accuracy"]))
    save_csv(output / "noise_mismatch.csv", mismatch)

    plt.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for method in ("Observation", "Forward", "Viterbi", "Smoothed"):
        ax.plot([5, 15, 30], [100*committed[str(n)]["metrics"][method]["accuracy"] for n in levels],
                "o-", label=method, color=COLORS[method])
    ax.set(xlabel="Noise mixing weight (%)", ylabel="Accuracy (%)", xticks=[5, 15, 30], ylim=(40, 100),
           title="Mandatory committed experiment (seed 42, T=200)")
    ax.legend(ncol=2)
    save_plot(fig, plots, "noise_accuracy")

    fig, ax = plt.subplots(figsize=(7, 3.8))
    for method in ("Observation", "Forward", "Viterbi", "Smoothed"):
        selected = [r for r in summary if r["method"] == method]
        means = np.array([r["mean_accuracy"] for r in selected])
        low, high = np.array([r["ci95_low"] for r in selected]), np.array([r["ci95_high"] for r in selected])
        offset = {"Observation": -0.8, "Forward": -.25, "Viterbi": .25, "Smoothed": .8}[method]
        ax.errorbar(np.array([5,15,30])+offset, 100*means, yerr=100*np.vstack((means-low, high-means)),
                    fmt="o-", capsize=4, label=method, color=COLORS[method])
    ax.set(xlabel="Noise mixing weight (%)", ylabel="Mean accuracy (%)", xticks=[5,15,30],
           title=f"{args.seeds} paired seeds, 95% bootstrap CI across sequences")
    ax.legend(ncol=2)
    save_plot(fig, plots, "multiseed_accuracy")

    fig, axes = plt.subplots(1, 3, figsize=(10, 3.4))
    for ax, noise in zip(axes, levels):
        cm = np.array(committed[str(noise)]["metrics"]["Viterbi"]["confusion_matrix"])
        ax.imshow(cm, cmap="Blues", vmin=0, vmax=100)
        for i in range(3):
            for j in range(3):
                ax.text(j, i, str(cm[i,j]), ha="center", va="center", color="white" if cm[i,j] > 50 else "black")
        ax.set(xticks=range(3), yticks=range(3), xticklabels=states, yticklabels=states,
               title=f"Noise weight {noise:.0%}", xlabel="Predicted")
    axes[0].set_ylabel("True state")
    fig.tight_layout()
    save_plot(fig, plots, "confusion_matrices")

    for name, result in {"high_noise": committed["0.3"], **extended}.items():
        truth = ([r["hidden_state"] for r in loader.load_sequence(.30)] if name == "high_noise"
                 else [r["hidden_state"] for r in loader.supplementary_stress_cases()[name]["rows"]])
        fig, axes = plt.subplots(2, 1, figsize=(9, 4.5), sharex=True,
                                 gridspec_kw={"height_ratios": [1.3, 1]})
        axes[0].step(range(len(truth)), [states.index(s) for s in truth], where="mid", label="Ground truth", color="black", alpha=.6)
        for method in ("Observation", "Forward", "Viterbi"):
            axes[0].plot([states.index(s) for s in result["predictions"][method]],
                         ".-", markersize=2, alpha=.65, label=method, color=COLORS[method])
        axes[0].set(yticks=range(3), yticklabels=states, title=name.replace("CUSTOM-", ""))
        axes[0].legend(ncol=4, fontsize=8, loc="upper right")
        for state in states:
            axes[1].plot([row[state] for row in result["forward_posteriors"]], label=state)
        axes[1].set(xlabel="Step", ylabel="Filtered probability", ylim=(0,1))
        axes[1].legend(ncol=3, fontsize=8)
        fig.tight_layout()
        save_plot(fig, plots, f"timeline_{name}")

    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(loader.DATA_DIR.iterdir()) if p.is_file()}
    result_document = dict(
        synthetic_data_notice=loader.SYNTHETIC_DATA_NOTICE,
        protocol={"length": 200, "committed_seed": 42, "noise_weights": levels,
                  "additional_seeds": list(range(1000,1000+args.seeds)),
                  "bootstrap_resamples": 2000, "bootstrap_seed": 20261128,
                  "known_noise": True, "truth_identical_across_noise": True,
                  "causal_methods": ["Observation", "Prior mode", "Forward"],
                  "offline_methods": ["Viterbi", "Smoothed"],
                  "macro_f1_zero_division": 0},
        environment={"python": sys.version.split()[0], "platform": platform.platform(),
                     "numpy": np.__version__, "matplotlib": matplotlib.__version__},
        input_sha256=hashes, committed=committed, scenarios=fixtures,
        scenario_audit=audits, supplementary_stress=extended,
        multiseed_summary=summary, paired_gains=paired, noise_mismatch=mismatch)
    (output / "results.json").write_text(json.dumps(result_document, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print("Synthetic benchmark results")
    print("Noise  Sensor accuracy  Forward  Viterbi  Smoothed")
    for noise in levels:
        m = committed[str(noise)]["metrics"]
        print(f"{noise:5.0%}  " + "  ".join(f"{m[method]['accuracy']:8.2%}" for method in ("Observation","Forward","Viterbi","Smoothed")))
    print(f"Saved results, predictions, fixture audit and plots to {output}")


if __name__ == "__main__":
    main()
