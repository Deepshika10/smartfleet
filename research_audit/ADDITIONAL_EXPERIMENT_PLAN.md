# Additional Experiment Plan (prioritized; all feasible in current codebase unless noted)

## A. Essential (revised paper)
1. **Run-separated RF vs LSTM table** — Objective: fair numbers. Input: CSV + saved models. Procedure: run-level split seed 42 (done this audit). Metrics: MAE/RMSE/R². Output: comparison table. Complexity: low (done — reuse values).
2. **LSTM actual-vs-pred + residuals** — done (`plots/lstm_actual_vs_pred.png`); embed + discuss high-RUL error.
3. **UQ calibration (PICP/MPIW)** — extend 60-seq subset to full 6123 test seqs; report PICP@80/95 + MPIW; reliability diagram. Complexity: medium (GPU/time; K=100 × 6123 forwards).
4. **Failure-risk definition** — no new experiment; insert `Φ((30-μ)/σ)` + sensitivity over horizons {15,30,60 d}. Low.
5. **SHAP disclosure** — rerun probe across healthy/mid/critical regimes + compare zeros vs real-data background (code change = new experiment, keep out of codebase or branch). Medium.

## B. Strongly recommended
6. **Ablation: window-inclusive LSTM** (predict RUL[i] from i-19..i) to remove staleness handicap. Medium (retrain).
7. **Seeded retraining ×3** for variance bars (set TF/numpy seeds; currently unseeded). Medium.
8. **C-MAPSS cross-domain appendix** (FD001, window 30, retrain same arch; disclose engine≠brake). High (new preprocessing).
9. **Conformal intervals** as calibrated alternative to ±1.96σ. Medium.

## C. Optional
10. Live API/DB end-to-end twin latency test; 11. Cost/vendor/maintenance ablation; 12. Rig-data collection protocol.
