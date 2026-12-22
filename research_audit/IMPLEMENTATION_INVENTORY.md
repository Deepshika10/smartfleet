# Implementation Inventory (source: read-only inspection 2026-12-16)

Legend: ✅ functional · ⚠️ partial/heuristic · 🧪 test-only · 📦 artifact · 🗂 stub/empty.

## simulator/
- `simulator/brake_pad_simulator.py` ✅ single-vehicle 5 s POST loop; `generate_sensor_data()` wear `U(0.005,0.02)` independent of braking/temp; floor 2.0 mm; hardcoded T0=10.0.
- `simulator/fleet_simulator.py` ✅ canonical multi-vehicle physics + `PROFILES` (4 regimes); `VehicleState.next_reading()`; `run_pipeline_for_vehicle()` posts to `/sensor-readings`.
- `simulator/continuous_fleet_simulator.py` ✅ live loop reusing fleet physics; resume clamp; intervals from `live_fleet_config.json`.
- `simulator/fleet_config.json`, `live_fleet_config.json` 📦 10-vehicle / 4-vehicle start states.
- `simulator/seed_non_brake_telemetry.py`, `reset_demo_data.py`, `smoke_16_tick.py`, `verify_demo_data.py` ✅ ops/smoke utilities.
- `simulator/test_*.py` 🧪 safety/config/simulator tests.

## ml/ — brake-pad RUL core
- `ml/data/generate_training_data.py` ✅ generator (NUM_RUNS=100, EOL 3.0 mm, coupled wear + RUL label); `brake_pad_training_data.csv` 📦 32,588 rows/100 runs.
- `ml/training/train_rul_model.py` ✅ RF(200) row-split train; `train_lstm_rul.py` ✅ LSTM 64/32-D0.2-Dense16 run-split train; `uncertainty/train_uncertainty_models.py` ✅ 5×RF ensemble.
- `ml/prediction/rul_predictor.py` ✅ RF infer; `lstm_rul_predictor.py` ✅ LSTM seq-20 infer; `uncertainty/mc_dropout.py` ✅ MC Dropout K=100 ±1.96σ; `uncertainty/uncertainty_predictor.py` ⚠️ RF-ensemble ±1σ (different method, same endpoint family).
- `ml/failure/failure_probability.py` ⚠️ Gaussian heuristic `Φ((30-μ)/σ)`, σ≥0.1, bands 0.9/0.7/0.4.
- `ml/explainability/shap_explainer.py` ⚠️ GradientExplainer, zeros `(1,20,4)` background, sum-over-time; mean-abs variant.
- `ml/common/health.py` ✅ shared health envelope; `ml/common/telemetry.py`, `stats.py`, `results.py`, `health_context.py` ✅ helpers.
- `ml/health/health_rules.py`, `ml/maintenance/scheduling_rules.py`, `ml/cost/cost_forecast_rules.py`, `ml/vendor/vendor_scoring.py` (+`vendors.json`), `ml/notifications/notification_rules.py`, `ml/battery|tire|oil/*_{config,data,health,prediction}.py` ✅ rules/stage-1 strategies (no ML training outside brake-pad).
- `ml/models/rul_model.pkl`, `lstm_rul_model.keras` (30,625 params), `lstm_scaler.pkl`, `uncertainty/rul_model_{1..5}.pkl` 📦 saved artifacts.
- `ml/**/test_*.py` 🧪 unit/integration tests. `ml/evaluation/`, `ml/preprocessing/` 🗂 empty.

## backend/
- `backend/app/main.py` ✅ ~50 inline endpoints (vehicles, components, sensor-readings ingest/validate incl. tire/oil/battery 422 guards, twin update/get/history/overview, predict-rul/uncertainty/lstm/explain/failure/health, maintenance, cost, vendor, procurement+approve/reject/cancel, notifications, simulator tick/config).
- `backend/app/models/*.py` ✅ 12 tables (wide `sensor_reading`; append-only `digital_twin_states` with NULL-able health/degradation + JSON context/snapshot).
- `backend/app/services/` ✅ `simulator_service` (in-DB ticks), `digital_twin_service` (`calculate_health_score` :277, `calculate_degradation_rate` :352, `determine_status` :382 + component-aware dispatch), `lstm_service.predict_from_sensor_readings`, `failure_probability_service`, `health_service`, maintenance/cost/vendor/procurement/notification + narrators, `component_guard`.
- `backend/app/schemas/` ✅ request shapes + tire/oil/battery validators; `backend/create_tables.py`, `migrate_*`, `init_prototype_fleet.py` ✅ ops; `backend/tests/` 🧪 pg/stage-4/generalization tests.

## frontend/ (`frontend/src/`)
- ✅ `main.tsx/App.tsx` routing 9 pages; `api/*.ts` + `hooks/*.ts`; `components/domain|predictions|simulator|maintenance|health|notifications|procurement|ui|layout`; `types/*`, `utils/*`; `__tests__/` 🧪. `dist/`, `node_modules/` 📦 build/deps.

## Root stubs
- `agents/`, `notifications/`, `vendor_service/` 🗂 EMPTY (verified `ls` — zero files). Functional code lives in `backend/app/services/` + `ml/` as above. Paper must not claim root agents/dirs as implemented modules.

## Key function map (selection)
| Function | File:lines | I/O |
|---|---|---|
| `generate_sensor_data()` | `simulator/brake_pad_simulator.py:29-64` | in: globals → out: `{vehicle,component,temperature,thickness,braking_frequency,mileage}` |
| `generate_vehicle_run()` | `ml/data/generate_training_data.py:13-126` | in: run_id → out: rows incl. derived `rul` |
| `calculate_health_score()` | `backend/app/services/digital_twin_service.py:277-350` | in: thickness,temperature,braking → out: 0–100 |
| `calculate_degradation_rate()` | `...:352-380` | in: prev_T,curr_T,Δkm → out: mm/km |
| `predict_rul()` | `ml/prediction/rul_predictor.py` | in: 4 scalars → out: days |
| `predict_rul_with_uncertainty()` (RF-ens) | `ml/uncertainty/uncertainty_predictor.py:18-87` | in: 4 scalars → out: mean/std/±1σ |
| `predict_with_uncertainty()` (MC) | `ml/uncertainty/mc_dropout.py:48-163` | in: 20-step seq → out: mean/std/±1.96σ,K=100 |
| `explain_lstm_prediction()` | `ml/explainability/shap_explainer.py:80-175` | in: 20-step seq → out: pred+Σ_time SHAP |
| `calculate_failure_probability()` | `ml/failure/failure_probability.py:7-51` | in: μ,σ → out: Φ((30-μ)/σ)+band |
