# Experimental Validation Report (all values measured this audit; venv python)

## Dataset — `ml/data/brake_pad_training_data.csv`
32,588 rows; 100 runs; rows/run mean 325.9 (308–346); cols run_id,time_step,temperature,thickness,braking_frequency,mileage,rul. Missing 0; duplicates 0. Ranges: temp 57.68–113.58 °C; thickness 2.9731–9.9781 mm (100 rows <3.0 mm = terminal sub-threshold steps); braking 8–29; mileage 20134.22–66485.22 km; RUL 0–49.84 d (mean 17.04, sd 10.87). corr(thickness,RUL)=0.9145; corr(mileage,RUL)=-0.4597. RUL synthetic-derived `RUL=(thickness-3.0)/(wear_rate·10)` (`generate_training_data.py:64-86`). NOT real-world.

## Models evaluated on identical 20 held-out runs [1,5,11,13,19,23,31,32,34,40,45,46,54,71,74,77,78,81,84,91] (seed 42)
| Model | Test rows/seqs | MAE (d) | RMSE (d) | R² |
|---|---|---:|---:|---:|
| RF (saved `rul_model.pkl`, RF-200) — all test rows | 6523 | 0.0711 | 0.1336 | 0.9998 |
| RF — LSTM-target rows only (t≥20, strict comparability) | 6123-aligned | 0.0664 | 0.1241 | 0.9998 |
| RF — leaky row-split replication (train script's own protocol) | 6518 | 0.0719 | 0.1387 | 0.9998 |
| LSTM (saved `.keras`, 30,625 params, 64/32-D0.2-Dense16, adam/mse, batch32, ES patience10) | 6123 seqs (20×4) | 3.1098 | 4.1182 | 0.8348 |

LSTM preds range 0.11–32.73, zero negatives (clipped). Plots: `plots/lstm_actual_vs_pred.png` (actual-vs-pred + residuals), raw `plots/lstm_eval.npz`.
Interpretation: RF ≈ exact inversion of deterministic label (target leakage by construction); LSTM disadvantaged (predicts `RUL[i]` from steps `i-20..i-1`, never current step). Gap is artefactual, not evidence RF is prognostically superior.

## Uncertainty (MC Dropout K=100, `model(X,training=True)`, ±1.96σ)
60 sampled test sequences: PICP@50% 0.033 · @80% 0.317 · @95% 0.417; MPIW@95% 3.92 d; mean σ 1.00 d; subset MAE 3.83 d. Verdict: severely under-covered/miscalibrated. Paper's `46.13±0.04 (46.09–46.17)` implies σ≈0.02 — ~50× below observed typical σ — NOT VERIFIED / not reproduced.

## Failure probability
Deterministic `Φ((30-μ)/σ)`, σ≥0.1, bands 0.90/0.70/0.40 (`failure_probability.py`). No classifier, no calibration, no empirical validation — heuristic risk score.

## SHAP (GradientExplainer, zeros `(1,20,4)` background, Σ over time)
Probe run 2 steps 50–70: pred 26.42 d; `{thickness +29.78, temp -2.18, braking -0.39, mileage -0.17}`; top=thickness. Dominance reflects label construction; zero baseline inflates magnitude. No interaction analysis in code.

## What was NOT run
Full training reruns, C-MAPSS, live API/DB end-to-end, exhaustive PICP over all 6123 seqs (subset only — cost), Figure-1 reproduction (data unavailable). All labelled NOT VERIFIED where applicable. No source files modified.
