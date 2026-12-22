# SmartFleet Technical Audit — Comprehensive Report

**Date:** 2026-12-16 · **Codebase:** `/Users/kdeepshika/Desktop/smartfleet` · **Method:** read-only inspection + safe experiments (no source files modified; outputs in `research_audit/`).

## 1. Codebase inventory (summary)

- `backend/app/main.py` — monolithic FastAPI app (~2000 lines); all ~50 endpoints inline (no routers). Key: `POST /sensor-readings`, `GET /sensor-readings`, `POST /digital-twin/update/{v}/{c}`, `GET /digital-twin/...`, `POST /predict-rul`, `/predict-rul-uncertainty`, `/predict-lstm`, `/explain-lstm`, `/failure-probability`, `/health-assessment`, maintenance/cost/vendor/procurement/notification suites, `GET /simulator/config`, `POST /simulator/tick`.
- `backend/app/database/database.py` — engine/SessionLocal/Base/get_db.
- `backend/app/models/` — `vehicles, components, sensor_reading` (single wide table for all 4 component types), `digital_twin_states` (append-only + NULL-able health/degradation), `rul_predictions, rul_uncertainty, failure_probability, health_assessments, maintenance_recommendations, vendor_recommendations, procurement_requests(+audit), notifications(+runs), cost_forecasts`. All relations via ForeignKey only.
- `backend/app/services/` — `simulator_service` (in-DB tick for 4 components), `digital_twin_service` (legacy Brake-Pad formulas byte-preserved + component-aware dispatch to Stage-1 health strategies), `lstm_service`, `failure_probability_service`, `health_service`, maintenance/cost/vendor/procurement/notification services + `*_narrator.py`, `component_guard.py`.
- `simulator/` — `brake_pad_simulator.py` (single-vehicle 5 s loop), `fleet_simulator.py` (multi-vehicle profiles light/moderate/heavy/aggressive), `continuous_fleet_simulator.py` (reuses fleet physics), `fleet_config.json`, `live_fleet_config.json`. Root `agents/`, `notifications/`, `vendor_service/` are **empty stubs**; functional equivalents live in `backend/app/services/` + `ml/`.
- `ml/` — Brake-Pad RUL only: `training/train_rul_model.py` (RF), `training/train_lstm_rul.py` (LSTM), `prediction/rul_predictor.py`, `prediction/lstm_rul_predictor.py`, `uncertainty/mc_dropout.py` (true MC Dropout) vs `uncertainty/uncertainty_predictor.py` + `train_uncertainty_models.py` (5×RF ensemble, ±1σ), `failure/failure_probability.py`, `explainability/shap_explainer.py` (GradientExplainer, zeros background). Saved: `ml/models/rul_model.pkl`, `lstm_rul_model.keras` (30,625 params), `lstm_scaler.pkl`, `uncertainty/rul_model_{1..5}.pkl`. `ml/evaluation/`, `ml/preprocessing/` empty. Full file inventory: see `IMPLEMENTATION_INVENTORY.md`.
- `frontend/src/` — React dashboard (Overview/Fleet/Predictions/Maintenance/Costs/Vendors/Procurement/Notifications/Simulator), api + hooks + domain/simulator/predictions components; tests under `__tests__/`.

## 2. Brake-pad simulator audit (verified)

Live simulators (A `brake_pad_simulator.py:36-55`, B `fleet_simulator.py:337-352` via `PROFILES :34-59`, C reuses B):
`braking=randint(lo,hi)`; `T=60+braking*1.2(+offset)+U(-5,5)`; `thickness-=U(wear_lo,wear_hi)` floored at `max(·,2.0)` (`MIN_THICKNESS_MM=2.0`); `mileage+=U(...)`. **Wear is independent of braking/temperature/mileage except via profile selection.** Linear cumulative wear + linear temp; single sensor 5 s tick (`:145`; `live_fleet_config.json` interval 5 s). Initials: A `T0=10.0 mm, 24500 km` (`:19-22`); B per-vehicle 5.2–10.0 mm (`fleet_config.json`); live 9.5/8.0/6.5/5.5 mm. No explicit failure flag; implicit floor 2.0 mm; EOL reference 3.0 mm lives in twin service, not simulator.
Training generator (`ml/data/generate_training_data.py:13-126`) is a **different coupled model**: `T0~U(9.5,10)`, `mileage~U(20000,50000)`, `while thickness>3.0` (EOL=3.0 mm); `braking~randint(8,29)`; `temp=60+1.4·b+N(0,4)`; `wear_rate=0.01+0.0005·b+0.0002·max(0,T-80)`; `wear=max(0.002,N(wear_rate,0.002²))`; `mileage+=U(20,80)`; `RUL=(thickness-3.0)/(wear_rate·10)`. Only nonlinear formulation (braking-proportional + T>80 kink).
**"Physics-informed" verdict:** NOT justified for live sims (empirical uniform random walk; no Archard/friction/thermal dynamics); the training generator is at best a weakly-motivated heuristic with an *assumed* daily-wear factor (×10). Paper must call this "synthetic heuristic degradation model".

## 3. Dataset & data-quality audit (measured, `ml/data/brake_pad_training_data.csv`)

32,588 rows, 100 runs (~326 rows/run, range 308–346), cols `run_id,time_step,temperature,thickness,braking_frequency,mileage,rul`. Zero missing, zero duplicated rows. Ranges: temp 57.7–113.6 °C; thickness 2.97–9.98 mm (100 rows <3.0 mm — final sub-threshold step per run); braking 8–29; mileage 20134–66485 km; RUL 0–49.84 d (mean 17.04 ± 10.87). corr(thickness,RUL)=0.915; corr(mileage,RUL)=-0.46. RUL is **derived, not measured**: deterministic function of `(thickness, wear_rate)` — model can invert the generator (target leakage by construction). Mileage is run-absolute (20k–66k offsets), not run-relative age. No real-world data anywhere. Scaling in LSTM script is correctly fit-on-train-only; RF script uses no scaling.

## 4. Digital Twin audit (verified)

Brake-Pad `calculate_health_score` (`digital_twin_service.py:277-350`): `thickness_score=(T-3)/7·100` clamped; temp ≤70→100 / 70–100 linear to 60 / >100→40; braking ≤10→100 / 10–25 linear to 70 / >25→60; `H=0.6·thickness+0.2·temp+0.2·braking` (0–100). Consistent with stated `H(t)=T(t)/T(0)·100` only for the thickness term with T(0)=10 assumed, not the full score — paper must not conflate them. `calculate_degradation_rate` (`:352-380`): `max(0,ΔT/Δkm)` mm/km, 4 dp, 0 if Δkm≤0 or regrowth. Units correct (mm/km). `determine_status`: ≥70 HEALTHY / ≥40 WARNING / else CRITICAL. Update route (`main.py:604-802`) uses latest reading only, compares against earlier thicker reading else hardcoded `10.0 mm` baseline; persists append-only `DigitalTwinState`; history endpoint returns newest-first, never overwrites. **Maturity:** one-way state-tracking mirror (telemetry→virtual), periodic/on-demand update, retained history — NOT a synchronized closed-loop twin (no virtual→physical feedback, no control, no online parameter identification). Legitimate claims: state mirroring, health scoring, degradation trending, history.

## 5. Random Forest audit (verified)

`train_rul_model.py`: features 4 instantaneous values → `rul`; `train_test_split(test 0.2, seed 42)` **row-wise (run leakage)**; `RandomForestRegressor(n_estimators=200, random_state=42)` defaults; MAE+R² report; saves `rul_model.pkl`. Inference `rul_predictor.py`: loads pickle, `max(0,·)`, 2 dp. Uses latest single reading only (no history).
Independent run-separated eval (this audit, 20 held-out runs, n=6523): **MAE 0.0711 d, RMSE 0.1336 d, R² 0.9998**; on LSTM-target rows MAE 0.0664. Near-perfect = learns generator equation, not degradation physics. Leaky row-split replication MAE 0.0719 — leakage barely matters because the mapping is near-deterministic.

## 6. LSTM audit (verified)

`train_lstm_rul.py`: SEQ=20, 4 features; run-level split (seed 42, no run overlap — good); MinMaxScaler fit-train-only (good); per-run sliding windows `F[i-20:i]→RUL[i]`; arch `LSTM(64,ret_seq)→Drop0.2→LSTM(32)→Drop0.2→Dense(16,relu)→Dense(1)` (30,625 params); `adam` default lr 0.001, mse/mae; `EarlyStopping(val_loss,patience 10,restore best)`; `fit(val_split 0.2,epochs 100,batch 32)`; saves `.keras` + `lstm_scaler.pkl`. No seed set for TF/numpy beyond split; no checkpoint file; no inverse-target scaling needed (RUL unscaled — correct).
Independent run-separated eval (this audit, 6123 seqs): **MAE 3.1098 d, RMSE 4.1182 d, R² 0.8348**; preds 0.11–32.73, no negatives (clipped at inference). Plot `plots/lstm_actual_vs_pred.png`. No systematic target leak beyond shared-generator caveat; errors grow at high RUL (see residual spread).

## 7. RF vs LSTM comparison (same 20 held-out runs, same RUL target)

| Model | MAE (d) | RMSE (d) | R² |
|---|---|---:|---:|
| Random Forest | 0.0664* / 0.0711 | 0.1241 / 0.1336 | 0.9998 |
| LSTM | 3.1098 | 4.1182 | 0.8348 |
\* RF on LSTM-target rows (i≥20) for strict comparability; second RF figure on all test rows.
RF wins by ~47× MAE because the RUL label is an instantaneous algebraic function of current thickness/wear — history adds nothing and windowing discards the most informative current step alignment (LSTM predicts `RUL[i]` from `i-20..i-1`, never seeing step i). Practically/statistically the gap is an artefact of label construction, not evidence RF is a better prognostics model. LSTM underperforms partly by design (stale window). Fairer future comparison: (a) predict `RUL[i]` from window ending at i inclusive, or (b) use a label requiring history (e.g., time-to-threshold under stochastic wear), or (c) evaluate multi-step-ahead.

## 8. MC Dropout audit (verified)

`mc_dropout.py`: `model(X,training=True)` K=100, dropout 0.2 inherited; `mean=mean`, `σ=std(ddof=0)`, bounds `mean±1.96σ`, lower clipped at 0, 2 dp. Math matches `RUL_mean=(1/K)Σ`, `RUL_std=√(1/K Σ²)` (population). Interval is an approximate Gaussian predictive interval, uncalibrated — NOT a confidence interval of the mean.
Calibration (this audit, 60 sampled test seqs): **PICP@50% 0.033, @80% 0.317, @95% 0.417; MPIW@95% 3.92 d; mean σ 1.00 d; subset MAE 3.83 d.** Severely under-covered/miscalibrated. The reported `46.13±0.04 d (46.09–46.17)` implies σ≈0.02 — ~50× smaller than typical σ≈1.0 measured here; NOT VERIFIED against current code/scaler (no such sample reproduced; likely a single healthy-regime draw, stale scaler, or K/σ misreport). Uncertainty does not grow reliably with degradation in samples checked (σ 0.43 near EOL vs 1.95 mid-life in 3 probes — inconsistent, needs full study).

## 9. Failure probability audit (verified)

`failure_probability.py:4-51`: `P(fail)=Φ((30-RUL)/σ)`, σ floored at 0.1, `FAILURE_HORIZON=30 d`; bands ≥0.90 CRITICAL / ≥0.70 HIGH / ≥0.40 MEDIUM / else LOW. Consumes latest `RULUncertainty` row (`main.py:1451-1528`); uncalibrated Gaussian heuristic on predicted RUL — **a risk score, not a calibrated classifier probability**. No trained classifier, no empirical failure labels, no threshold justification given. Accurate description: `P(RUL_true<30 d | N(RUL_pred,σ²))`. Paper must not call it validated failure probability.

## 10. SHAP audit (verified)

`shap_explainer.py`: `shap.GradientExplainer` with single **all-zeros background** `(1,20,4)` (`:72-75`) — not real/baseline data; 3-D handled by reshape `(1,20,4)`; per-step values **summed over time** (`:159`) (or mean-|·| variant `:243`); per-prediction + argmax feature. Live verification (run 2, steps 50–70): pred 26.42 d, contributions `{thickness +29.78, temp -2.18, braking -0.39, mileage -0.17}` → thickness dominates because the label is algebraically thickness-driven — reflects generator construction, not discovered physics. Zero-baseline inflates thickness attribution (zeros ≈ far from data manifold). No interaction analysis present. Claims limited to "local additive attribution under zero baseline".

## 11. Reproducibility

Generator has no seed (uses `np.random` unseeded) — dataset not regenerable bit-identically (only the committed CSV is fixed). Splits use seed 42; TF training unseeded; RF seeded. Checkpoints: only final artifacts, no best-epoch files. Reported paper numbers (incl. 46.13±0.04) not reproduced — treat as NOT VERIFIED. Experiments needed: §15 / `ADDITIONAL_EXPERIMENT_PLAN.md`.

## 12. Public-dataset feasibility

C-MAPSS (NASA turbofan, run-to-failure, 21 sensors + operating settings; RUL labels derived) is the standard RUL benchmark but is **engine degradation, not brake-pad** — must never be presented as brake validation. Compatible with LSTM+MC-Dropout+SHAP pipeline after windowing refactor; requires retraining, sensor mapping doc, domain-shift discussion. Battery (NASA B0005 etc.) fits `ml/battery/`; tire/brake public wear datasets are scarce — recommend C-MAPSS **only** as cross-domain generalization appendix + disclose mismatch, or collect rig data.

## 13. Math/scientific audit

- Thickness update `T(t+1)=T(t)-ΔT`: live code `ΔT~U(lo,hi)` (profile-dependent constants); training code `ΔT=max(0.002,N(0.01+0.0005b+0.0002max(0,T-80),0.002²))`. No Archard law — correct in report, absent in code.
- Health: implement `H=0.6·clip((T-3)/7·100)+0.2·Ts+0.2·Bs` (implemented correctly per spec; spec itself is heuristic weighting, not derived).
- Degradation rate `ΔT/Δkm` mm/km implemented correctly incl. guards.
- LSTM equations in manuscript garbled (reviewer-noted) — replace with standard gate equations + `input (20,4)` spec from `train_lstm_rul.py:195-226`.
- MC Dropout equations correct as population mean/std; interval is Gaussian approx, uncalibrated.
- `P(failure|X)` undefined in paper; code is `Φ((30-μ)/σ)` — insert this, labelled heuristic.
- SHAP: `φ` aggregation `Σ_time` must be stated with zero-baseline caveat.

## 14–15. Reviewers & next experiments

See `REVIEWER_RESPONSE_MATRIX.md` (all three reviewers, evidence + required actions + suggested revisions) and `ADDITIONAL_EXPERIMENT_PLAN.md` (Essential / Strongly recommended / Optional with objectives, inputs, procedures, metrics, outputs, complexity).

## Artefacts & commands (this audit)

- Dataset stats, RF/LSTM eval, 60-seq MC-Dropout PICP/MPIW, single SHAP probe — via `venv/bin/python` heredocs (see §5–8 values).
- `research_audit/plots/lstm_actual_vs_pred.png`, `lstm_eval.npz`.
- Every metric above is measured; unreproduced paper figures are labelled NOT VERIFIED. No source files modified.
