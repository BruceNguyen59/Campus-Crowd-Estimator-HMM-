# Validation record

Date: 2026-11-28. Runtime: Python 3.11.18 on Linux. Primary dependency versions: Streamlit 1.39.0, NumPy 1.26.4, pandas 2.2.3, matplotlib 3.9.2, pytest 8.3.3, PyArrow 17.0.0, Altair 5.4.1.

## Completed checks

- `python -m pytest tests -q`: 85 tests pass.
- Independent exponential path enumeration checks all 16 binary observation sequences of length four, comparing Forward marginals, smoothed marginals, Viterbi path and log score, and total evidence.
- Twenty independent random two-state models verify optimal scores against enumeration.
- Numerical and API tests cover zero probabilities, impossible evidence, deterministic ties, empty inputs, one observation, unknown labels, invalid models/noise, no mutation, and a 12,000-observation stream.
- CSV tests cover observation-only and labeled data, UTF-8 BOM, invalid labels, negative/duplicate steps, malformed rows, duplicate columns, missing values, empty input, and row limits.
- A truth-label replacement check confirms identical predictions and posteriors after changing every synthetic truth label.
- All three original committed CSV files regenerate byte for byte, and hidden trajectories remain identical across the three noise regimes.
- All four required scenarios decode successfully with their exact original settings.
- Streamlit AppTest checks default rendering, evaluation mode, smoothing, reset, seeking, noise changes, every scenario, additional stress cases, and an empty upload state.
- `experiment.py --seeds 100` completes the required experiment plus 300 additional sequences (100 seeds × 3 noise weights), bootstrap intervals, mismatch grid, and constructed stress cases.
- Local Streamlit server starts successfully and exposes its health endpoint.
- The original JSON checksum mismatches are preserved and separately audited. Current digests match `SHA256SUMS.verified`.

## Browser UI validation

A headless Chromium 158.0.8127.0 run opened the actual Streamlit app, verified that Play advanced the received count from 1/200 to 4/200, and verified that Pause held it at 4/200. It also enabled Evaluation mode and selected the constructed sensor-bias case without app errors. Actual screenshots and the machine-readable result are in `docs/final_report_assets/`. This resolves the earlier local-browser reachability limitation. It remains a functional smoke test, not a measured usability study.

## Reproducibility boundaries

Accuracy, predictions, fixture generation, and bootstrap values are deterministic under the included protocol. Wall-clock runtimes vary by machine and are not controlled performance comparisons. Real sensor data, deployment safety, and real-world calibration are outside this synthetic assignment.

## Word report review

The official report follows the supplied AIN Word template and submission guide. The new package uses the original Midterm deck only and has no Final slide deck. The report contains 15 main-body pages; front matter, references and appendices are excluded. It uses monochrome evidence, native Word equations, numbered captions, a populated editable contents field, and the group-confirmed author/contribution information. The DOCX is rendered for page and layout verification before delivery.

The cover now reuses the original template's paragraphs, member and instructor tables, embedded HANU logo, and page border. Only the project/group/class/member/date placeholders are filled. Section layouts, running headers and footers, all style definitions, and the separate Table Text style are preserved from the template. The final render is checked across all 21 pages, including the 15-page main body.

## Midterm evidence update

The supplied PRJ_06.pdf has 17 slides. Its Viterbi table on slide 14 matches the final committed-file accuracies exactly (82.00%, 75.50%, 66.50%). The document distinguishes those historical reported scores from the newly run 100-seed experiment. The PDF is added to slides/ without changing its bytes. Its title-page metadata omissions are documented in SUBMISSION_STATUS.md. The group-supplied GitHub URL is recorded in README.md, submission_metadata.json and PROVENANCE.json.
