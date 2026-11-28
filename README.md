# Project 06 — Campus Crowd State Estimator

**Class:** 66FIT3AIN-TT02 · **Group:** G04 · **Project:** P06

**All observations, hidden states, and measurements are synthetic educational data. This is not a real campus occupancy or safety system.**

Group members: Nguyễn Đỗ Đức Anh (2401240036, representative), Nguyễn Đức Minh Nhật (2401240047), and Đỗ Vũ Trí Hải (2401240035).

Group GitHub repository: [BruceNguyen59/Campus-Crowd-Estimator-HMM-](https://github.com/BruceNguyen59/Campus-Crowd-Estimator-HMM-).

The [course starter repository](https://github.com/vinhnt21/ain-projects/tree/main/project-06-hmm-traffic) is the upstream source. Source commit: `3ce4b438e9e1de0e887aa49f969376860ee422c3`.

## Install and run (Python 3.11)

Run these commands in the directory containing this README and `requirements.txt`: `code/` in the submission ZIP, or the repository root when the source files are published there.

Linux / macOS:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run starter/app.py
```

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run starter/app.py
```

The single application command is `python -m streamlit run starter/app.py`. Open the local address printed by Streamlit, normally `http://localhost:8501`. Press Ctrl+C to stop. Once dependencies are installed, the application runs offline. The launcher scripts `run.sh` and `run.bat` are optional conveniences.

For the complete tested dependency set, install `requirements-lock.txt` instead. PyArrow 17 is pinned for compatibility with NumPy 1.26.4.

## Reproduce results

```bash
python experiment.py --seeds 100
python -m pytest tests -q
python scripts/verify_data.py
```

The experiment writes all required benchmark metrics, exact scenario inputs, additional-seed runs, bootstrap intervals, predictions, and scientific figures under `results/`. It evaluates the three committed 200-step seed-42 streams and 100 additional paired seeds (1000–1099) for each noise condition. The same seed preserves the hidden trajectory across noise weights. `--output results_rerun` preserves the included output set.

The test suite passes 85 cases on Python 3.11.18, including an independent exhaustive oracle, numerical edge cases, byte-identical CSV regeneration, no-label-leakage checks, and Streamlit integration. Browser evidence in `docs/final_report_assets/browser_check.json` confirms that Play advances the stream and Pause holds its position.

## Main results

| Noise mixing weight | Observation baseline | Forward | Viterbi | Smoothing |
|---|---:|---:|---:|---:|
| 5% | 82.50% | 82.50% | 82.00% | 84.00% |
| 15% | 76.50% | 76.50% | 75.50% | 78.00% |
| 30% | 69.00% | 70.00% | 66.50% | 69.00% |

Across the 100 additional seeds at 30% weight, the observation baseline averages 70.33%, Forward 70.875%, Viterbi 71.99%, and smoothing 73.01%. Viterbi's paired gain is 1.66 percentage points with a 95% bootstrap interval of [0.93, 2.40]. Both unfavorable individual-trace results and repeated-seed results are retained.

Noise is an emission mixing weight: `B_eta = (1-eta) * B_base + eta/3`. It is different from the measured wrong-reading rate. Viterbi maximizes the probability of a whole path, rather than the number of correct individual labels.

## Inference API and architecture

`starter/traffic_core.py` implements Forward, scaled Backward, smoothing, and log-space Viterbi using the Python standard library. No HMM package or external AI API substitutes for these operations. `loader.py` handles input infrastructure; `evaluation.py` scores decoded labels; `app.py` presents only received-prefix predictions.

```python
from starter.loader import load_hmm_config
from starter.traffic_core import forward, viterbi, with_noise
config = with_noise(load_hmm_config(), 0.30)
beliefs = forward(["LOW", "LOW", "HIGH"], config)
path, log_joint = viterbi(["LOW", "LOW", "HIGH"], config)
```

`viterbi` returns **joint log probability**, following the assignment README. The original stub's probability wording is supported by `viterbi_probability`; its numeric probability may underflow on long streams. Backward returns messages, not normalized posteriors. Smoothing uses later received observations when revising earlier states.

Each DP pass takes O(T N²) time. The displayed history and backpointers take O(T N) space. Playback recomputes prefixes, giving O(T² N²) cumulative work over an entire stream. This favors transparent 200-step demonstrations over a production throughput claim.

## Dashboard and inputs

The sidebar selects a committed benchmark, any of the four required fixtures, a constructed stress case, or a CSV. Controls include Play/Pause, Reset, a step slider, and playback speed. Evaluation mode adds synthetic truth and metrics. Optional smoothing revises the received prefix. Every inference call receives observation labels only.

Minimum CSV:

```csv
observation
LOW
LOW
MEDIUM
HIGH
```

Optional `step` values must be nonnegative and strictly increasing. An optional `hidden_state` column enables evaluation and must contain a valid label in every row. Labels are case-sensitive. Limits: 2 MB and 10,000 rows. Examples are in `data/examples/`. Unknown labels and malformed input produce clear errors; unlabeled data never receives an invented accuracy score.

## Word report reproduction

The official deliverable is the Word report in the package's `report/` folder. It follows the supplied template, uses English text and IEEE citations, and has 15 main-body pages in the verified render. Cover, abstract, contents, references, and appendices are excluded from that count.

```bash
python -m pip install -r requirements-report.txt
python scripts/render_final_report_figures.py
python scripts/build_final_report.py
```

The builder uses `docs/final_report_template.docx`, `submission_metadata.json`, actual experiment outputs, and `results/midterm_evidence.json` for the supplied presentation scores. Captions use Word sequence fields, equations use native Word math, and the populated table of contents has internal links and an editable TOC field. Refresh the contents in Word after making layout changes.

Final-result tables come from `results/results.json` and `results/multiseed_runs.csv`. The reported Midterm comparison row is transcribed from slide 14 and recorded with its original PDF hash in `results/midterm_evidence.json`. Mean ± standard deviation uses the sample standard deviation. The monochrome numerical figures are regenerated from those outputs. Browser screenshots are actual UI evidence, included as assets; they contain only synthetic data. The architecture source is `docs/final_report_assets/architecture.dot`.

## Official package layout

The submission prefix is `66FIT3AIN-TT02_G04_P06`. The official archive contains one matching root folder with exactly `slides/`, `code/`, and `report/` beneath it.

- `slides/66FIT3AIN-TT02_G04_P06_midterm_slides.pdf`: the exact PDF already presented at Midterm.
- `code/`: this clean, runnable source tree.
- `report/66FIT3AIN-TT02_G04_P06_report.docx`: the final Word report.

The supplied 17-slide Midterm PDF is included unchanged. Its slide 14 reports Viterbi accuracies of 82.00%, 75.50%, and 66.50%, matching the final committed-file rerun. There is **no Final slide deck**. To package again with that original PDF:

```bash
python scripts/package_final_submission.py --midterm-slides /path/to/original_midterm.pdf
```

`--allow-incomplete` can create a clearly marked working package while the actual Midterm PDF is missing. That package is not an official complete submission. No repository publication or academic submission is performed by the packager. The group GitHub URL is recorded above and in `submission_metadata.json`. The supplied deck is preserved as presented; its first page lacks the course/class/group/member details requested in guide section 4.1, so that presentation-metadata issue remains for the group to resolve with its instructor.

## Integrity, limitations, and transparency

The upstream checksum manifest disagrees with the two original JSON files. All three CSV digests match. Original inputs and the original manifest are preserved; `SHA256SUMS.verified` and `results/upstream_checksum_audit.json` document the actual values. The three original empty-solver assertions were replaced with implemented-behavior checks, while all original data/generator checks remain.

The primary evaluation uses fixed supplied parameters and known noise weights. It establishes synthetic behavior, not real-campus reliability, calibrated risk, or safety. Duration, timetables, and correlated sensor faults can violate model assumptions. The brief-spike case recovers only two of five HIGH timestamps despite strong overall accuracy.

Contribution percentages and AI assistance are recorded in the report appendices. See `HUONG_DAN_VI.md` for Vietnamese setup and defense preparation.
