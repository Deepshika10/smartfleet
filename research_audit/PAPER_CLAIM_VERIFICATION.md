# Paper Claim Verification

- "Physics-informed simulation" — **Incorrect**: live wear uniform independent of physics (`simulator/brake_pad_simulator.py:47-55`); training generator heuristic (`ml/data/generate_training_data.py:42-56`).
- "Digital Twin with two-way synchronization" — **Unsupported**: one-way mirror, no feedback (`backend/app/main.py:604-802`).
- "Multi-agent system" — **Incorrect**: root `agents/` empty; monolith + services.
- "RF RUL predictor" — **Supported** (`ml/training/train_rul_model.py`, `ml/prediction/rul_predictor.py`); but near-perfect scores reflect label determinism — **Partially supported** as prognostics evidence.
- "LSTM RUL predictor (config as paper)" — **Supported** arch/split verified (`ml/training/train_lstm_rul.py:195-281`); performance R² 0.83 verified — **Supported**; any better numbers in manuscript — **Not verified**.
- "MC Dropout uncertainty ±1.96σ" — **Supported** as implemented (`ml/uncertainty/mc_dropout.py:104-128`); "calibrated / 46.13±0.04" — **Incorrect/unverified** (measured PICP95 0.417, typical σ≈1.0).
- "P(failure|X)" — **Unsupported** as probability; code is uncalibrated Gaussian heuristic (`ml/failure/failure_probability.py:29-32`) — rephrase required.
- "SHAP explainability" — **Partially supported** (GradientExplainer, zeros baseline, sum-time); "feature interactions" — **Unsupported** (no such code).
- "Real-world validation" — **Incorrect**: all data synthetic; no real telemetry found.
- "Additional components (tire/oil/battery) predictive" — **Partially supported**: health rules + validation exist; ML RUL only for brake-pad.
- "Procurement/dashboard/notifications implemented" — **Supported** as software modules (`backend/app/services/`, `frontend/src/`); relevance to prognostics claim — limited.
