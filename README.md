# SmartFleet

SmartFleet is an Agentic AI Predictive Maintenance System and fleet management platform. It features real-time vehicle monitoring, telemetry ingestion, digital twin state tracking, and machine-learning-driven predictive maintenance.

---

## ✨ Features Implemented

### 1. Backend API (FastAPI)
The core of the system is built on FastAPI with a PostgreSQL database (using SQLAlchemy). It exposes REST API endpoints for:
- **Vehicle & Component Management**: Registering new vehicles and components (e.g., brake pads).
- **Telemetry Ingestion**: Accepting continuous sensor readings (temperature, thickness, braking frequency, mileage).
- **Digital Twin Engine**: Endpoints to calculate real-time health scores, degradation rates (mm/km), and status updates.

### 2. Machine Learning & Predictive Maintenance
The system implements advanced predictive capabilities located in the `ml/` directory:
- **RUL (Remaining Useful Life) Prediction**: Predicts how many days/cycles a component has left before failure.
  - *RandomForest Model*: Baseline predictor based on latest sensor telemetry.
  - *LSTM Deep Learning Model*: Sequence-based predictions using historical sliding windows of sensor readings.
- **Uncertainty Quantification**: Implements Monte Carlo Dropout for LSTM models to calculate prediction confidence, outputting lower and upper bounds for RUL.
- **Explainable AI (XAI)**: SHAP-based explainer to understand feature importance and why the LSTM made specific predictions.
- **Failure Probability**: Calculates the real-time probability of component failure.

### 3. Telemetry Simulator
Located in the `simulator/` directory, `brake_pad_simulator.py` generates synthetic, real-time sensor data. It mimics realistic wear-and-tear by continuously degrading brake pad thickness based on simulated braking frequencies and increasing mileage, continuously feeding the Backend API.

*(Note: Frontend, Notification and Agent modules are stubbed for future implementation).*

---

## 🛢️ Database Management (PostgreSQL)

SmartFleet connects to PostgreSQL using the connection string configured in `.env`:

```env
DATABASE_URL=postgresql://smartfleet_user:smartfleet123@localhost:5432/smartfleet
```

### PostgreSQL Service Commands (Homebrew)

Use these commands to manage your local PostgreSQL service:

* **Stop PostgreSQL:**
  ```bash
  brew services stop postgresql@16
  ```

* **Start PostgreSQL:**
  ```bash
  brew services start postgresql@16
  ```

* **Restart PostgreSQL:**
  ```bash
  brew services restart postgresql@16
  ```

* **Check Service Status:**
  ```bash
  brew services list
  ```

---

## 💻 Connecting to the Database

### Access Database via `psql` CLI:
```bash
# Connect using local Unix socket
psql smartfleet

# Connect using host, user, and password
psql -h localhost -p 5432 -U smartfleet_user -d smartfleet
```
Useful `psql` Commands:
* `\dt` – List all tables (`vehicles`, `components`, `sensor_reading`, `digital_twin_states`, etc.)
* `\d <table_name>` – Describe table schema
* `\q` – Quit `psql`

---

## 🚀 Quick Start

1. **Install Dependencies & Set up Environment:**
   Ensure `.env` exists with valid database configuration.

2. **Database Initialization:**
   Create all necessary tables:
   ```bash
   python backend/create_tables.py
   ```

3. **Run Backend API:**
   Start the FastAPI server:
   ```bash
   source venv/bin/activate
uvicorn backend.app.main:app --reload
   uvicorn backend.app.main:app --reload
   ```

4. **Run the Simulator (Optional):**
   In a separate terminal, start the sensor simulator to feed real-time data into the API:
   ```bash
   python simulator/brake_pad_simulator.py
   ```
