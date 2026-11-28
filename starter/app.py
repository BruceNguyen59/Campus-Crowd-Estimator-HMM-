"""Local synthetic crowd dashboard. Run: streamlit run starter/app.py."""
from __future__ import annotations

import sys
import hashlib
import io
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from starter import loader, traffic_core
from starter.evaluation import classification_metrics, marginal_labels

st.set_page_config(page_title="Campus Crowd Estimator", page_icon="🚶", layout="wide")
st.title("Campus Crowd Estimator")
st.caption("Project 06 · Discrete Hidden Markov Model · FIT HANU")
st.warning(loader.SYNTHETIC_DATA_NOTICE)

config = loader.load_hmm_config()
scenarios = loader.load_scenarios()
extra = loader.supplementary_stress_cases()
for key, value in {"playing": False, "cursor": 0}.items():
    if key not in st.session_state:
        st.session_state[key] = value


def reset():
    st.session_state.playing = False
    st.session_state.cursor = 0


with st.sidebar:
    st.header("Sensor stream")
    source = st.selectbox("Data source", ["Committed benchmark", "Required scenario", "Additional stress case", "Upload CSV"], on_change=reset)
    if source == "Committed benchmark":
        noise = st.selectbox("Noise mixing weight", [.05, .15, .30], index=1,
                             format_func=lambda v: f"{v:.0%}", on_change=reset)
        sequence = loader.load_sequence(noise)
        stream_name = f"Committed seed 42, noise weight {noise:.0%}"
    elif source == "Required scenario":
        name = st.selectbox("Scenario", [s["id"] for s in scenarios], on_change=reset)
        chosen = next(s for s in scenarios if s["id"] == name)
        st.caption(chosen["description"])
        st.caption("Exact sequence from the provided seed and generator. Its behavior is measured in results/scenario_audit.csv.")
        noise = chosen["generator"]["noise_level"]
        sequence = loader.load_scenario(name)
        stream_name = name
    elif source == "Additional stress case":
        name = st.selectbox("Constructed stress case", list(extra), on_change=reset)
        st.caption("Additional synthetic test constructed for this submission. These trajectories deliberately depart from the fitted transition process.")
        noise, sequence = extra[name]["noise_level"], extra[name]["rows"]
        stream_name = name
    else:
        upload = st.file_uploader("CSV with observation column", type=["csv"], on_change=reset)
        st.caption("Labels: LOW, MEDIUM, HIGH. Optional columns: step, hidden_state. Limit: 10,000 rows and 2 MB. Use synthetic data.")
        noise = st.number_input("Assumed noise mixing weight", min_value=0.0, max_value=1.0,
                                value=.15, step=.05, on_change=reset)
        if upload is None:
            st.info("Choose a CSV file to begin.")
            st.stop()
        try:
            if upload.size > 2_000_000:
                raise ValueError("CSV exceeds the 2 MB upload limit")
            sequence = loader.parse_sequence(upload.getvalue().decode("utf-8-sig"))
        except (ValueError, UnicodeDecodeError) as exc:
            st.error(str(exc))
            st.stop()
        stream_name = upload.name
    st.caption("Noise weight controls emission blending. It is different from the measured sensor error rate.")
    st.divider()
    has_truth = all("hidden_state" in row for row in sequence)
    evaluation_mode = st.checkbox("Evaluation mode", value=False, disabled=not has_truth)
    evaluation_mode = evaluation_mode and has_truth
    if not has_truth:
        st.caption("Ground truth is absent. Inference is available, evaluation is disabled.")
    show_smoothing = st.checkbox("Show smoothing on received prefix", value=False)
    speed = st.select_slider("Playback interval (seconds)", options=[.2, .5, 1.0, 2.0], value=.5)
    st.divider()
    play, pause = st.columns(2)
    if play.button("▶ Play", use_container_width=True):
        if st.session_state.cursor >= len(sequence) - 1:
            st.session_state.cursor = 0
        st.session_state.playing = True
    if pause.button("⏸ Pause", use_container_width=True):
        st.session_state.playing = False
    if st.button("↺ Reset", use_container_width=True):
        reset()
    st.caption("Forward uses only observations received so far. Viterbi reconstructs the received prefix and may revise past states.")

identity = hashlib.sha256(repr((stream_name, noise, sequence)).encode()).hexdigest()
if st.session_state.get("stream_identity") != identity:
    reset()
    st.session_state.stream_identity = identity

model = traffic_core.with_noise(config, noise)
st.subheader(stream_name)


@st.cache_data(show_spinner=False, max_entries=32)
def decode(observations, model, smoothing):
    beliefs = traffic_core.forward(observations, model)
    path, score = traffic_core.viterbi(observations, model)
    smoothed = traffic_core.smooth(observations, model) if smoothing else None
    return beliefs, path, score, smoothed


def timeline_chart(frame, state_order):
    long = frame.melt("Step", var_name="Series", value_name="State")
    chart = alt.Chart(long).mark_line(interpolate="step-after", point=True).encode(
        x=alt.X("Step:Q", title="Received step"),
        y=alt.Y("State:O", sort=state_order, title="Crowd state"),
        color=alt.Color("Series:N", scale=alt.Scale(domain=["Observation", "Forward", "Viterbi", "Smoothed", "Ground truth"],
                                                   range=["#9099a7", "#16897a", "#285bba", "#a1519c", "#20252d"])),
        tooltip=["Step:Q", "Series:N", "State:O"],
    ).properties(height=300)
    return chart


@st.fragment(run_every=speed if st.session_state.playing else None)
def playback():
    # Timed fragment reruns keep Play/Pause controls responsive without blocking sleeps.
    if st.session_state.playing:
        if st.session_state.cursor < len(sequence) - 1:
            st.session_state.cursor += 1
        else:
            st.session_state.playing = False
            st.rerun()
    if len(sequence) > 1:
        st.slider("Playback step (row index)", 0, len(sequence)-1, key="cursor")
    else:
        st.caption("Single-observation stream")
    cursor = min(st.session_state.cursor, len(sequence)-1)
    prefix = sequence[:cursor + 1]
    observations = [row["observation"] for row in prefix]
    try:
        beliefs, path, log_joint, smoothed = decode(observations, model, show_smoothing)
    except ValueError as exc:
        st.error(f"Inference cannot continue: {exc}")
        return
    filtered = marginal_labels(beliefs)
    current = beliefs[-1]
    confidence = max(current.values())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Sensor reading", observations[-1])
    c2.metric("Filtered state", filtered[-1])
    c3.metric("Filtered confidence", f"{confidence:.1%}")
    c4.metric("Received observations", f"{len(prefix)} / {len(sequence)}")
    if confidence < .6:
        st.info("The model is uncertain about the current state. Inspect the full distribution below.")
    left, right = st.columns([1, 2])
    with left:
        st.markdown("**Current filtered distribution**")
        distribution = pd.DataFrame({"State": list(current), "Probability": list(current.values())})
        st.altair_chart(alt.Chart(distribution).mark_bar().encode(
            x=alt.X("State:N", sort=config["hidden_states"]),
            y=alt.Y("Probability:Q", scale=alt.Scale(domain=[0,1])),
            color=alt.Color("State:N", legend=None),
            tooltip=["State:N", alt.Tooltip("Probability:Q", format=".2%")]
        ).properties(height=280), use_container_width=True)
    timeline = pd.DataFrame({"Step": [row["step"] for row in prefix],
                             "Observation": observations, "Forward": filtered, "Viterbi": path})
    if smoothed is not None:
        timeline["Smoothed"] = marginal_labels(smoothed)
    if evaluation_mode:
        timeline["Ground truth"] = [row["hidden_state"] for row in prefix]
    with right:
        st.markdown("**State timeline**")
        st.altair_chart(timeline_chart(timeline, config["hidden_states"]), use_container_width=True)
    st.markdown("**Beliefs over time**")
    belief_frame = pd.DataFrame(beliefs, index=timeline["Step"])
    belief_frame.index.name = "Step"
    st.line_chart(belief_frame, height=220)
    st.caption(f"Viterbi joint log probability for received prefix: {log_joint:.4f}. This score is not confidence or a normalized path posterior.")
    if evaluation_mode:
        truth = timeline["Ground truth"].tolist()
        comparison = []
        for name, predicted in (("Observation baseline", observations), ("Forward (causal)", filtered), ("Viterbi (prefix reconstruction)", path)):
            metric = classification_metrics(predicted, truth, config["hidden_states"])
            comparison.append({"Method": name, "Accuracy": metric["accuracy"], "Macro F1": metric["macro_f1"]})
        st.markdown("**Evaluation on received prefix**")
        st.dataframe(pd.DataFrame(comparison).style.format({"Accuracy": "{:.1%}", "Macro F1": "{:.3f}"}), use_container_width=True, hide_index=True)
        st.caption("Viterbi can use later observations within this prefix to revise earlier decisions. Macro F1 averages all model states, assigning 0 to undefined per-class scores.")
        cm = classification_metrics(path, truth, config["hidden_states"])["confusion_matrix"]
        with st.expander("Viterbi confusion matrix (true rows, predicted columns)"):
            st.dataframe(pd.DataFrame(cm, index=config["hidden_states"], columns=config["hidden_states"]))
    export = timeline.copy()
    for state in config["hidden_states"]:
        export[f"P_{state}"] = [row[state] for row in beliefs]
    st.download_button("Download received predictions (CSV)", export.to_csv(index=False).encode(),
                       file_name="received_predictions.csv", mime="text/csv")
    with st.expander("Received observations and predictions"):
        st.dataframe(export, use_container_width=True, hide_index=True)


playback()
with st.expander("Model and algorithm details"):
    st.markdown("`Forward`: P(Xₜ | y₁:ₜ). `Viterbi`: most likely joint state path for the received prefix. `Smoothed`: P(Xₜ | y₁:ₖ), where k is the current playback position. The last smoothed marginal equals the last filtered marginal.")
    st.markdown("All algorithms use fixed provided parameters. No HMM package, external AI API, or hidden-state labels enter inference.")
    st.write("Transition matrix (source rows, destination columns)")
    st.dataframe(pd.DataFrame(model["transition_matrix"]).T)
    st.write("Emission matrix after noise blending")
    st.dataframe(pd.DataFrame(model["emission_matrix"]).T)
    st.caption("Synthetic accuracy does not establish performance on real campus traffic. Independent calibration and validation would be needed.")
