import sys
import os

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))

if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database.database import get_db
from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.schemas.vehicle import VehicleCreate
from app.schemas.component import ComponentCreate
from app.schemas.sensor_reading import SensorReadingCreate
from app.models.failure_probability import FailureProbability
from app.models.health_assessment import HealthAssessment
from app.models.digital_twin import DigitalTwinState
from app.services.digital_twin_service import (
    calculate_health_score,
    determine_status,
    calculate_degradation_rate
)
from datetime import datetime
from app.models.prediction import RULPrediction
from app.models.uncertainty import RULUncertainty

from ml.uncertainty.uncertainty_predictor import (
    predict_rul_with_uncertainty
)

from app.services.lstm_service import (
    predict_from_sensor_readings
)

from ml.explainability.shap_explainer import (
    explain_lstm_prediction
)
from app.services.failure_probability_service import (
    predict_failure_probability
)

from app.services.health_service import (
    assess_vehicle_component
)

from app.schemas.maintenance import RecommendationStatusUpdate
from app.schemas.procurement import (
    ProcurementApprovalRequest,
    ProcurementCancellationRequest,
    ProcurementRejectionRequest,
)
from app.schemas.notification import (
    NotificationDismissRequest,
    NotificationResolveRequest,
)
from app.schemas.simulator import SimulatorTickRequest
from app.services.maintenance_service import (
    get_latest_schedule,
    get_pair_recommendations,
    run_fleet_schedule,
    update_recommendation_status,
)

from app.services.cost_forecast_service import (
    get_forecast_history,
    get_latest_forecast,
    get_vehicle_forecast,
    run_cost_forecast,
)

from app.services.vendor_optimization_service import (
    get_latest_vendor_schedule,
    get_pair_vendor_recommendations,
    get_vendor_history,
    run_vendor_optimization,
)

from app.services.notification_service import (
    dismiss_notification,
    get_latest_notifications,
    get_notification,
    get_notification_history,
    get_notification_summary,
    mark_acknowledged,
    mark_read,
    resolve_notification,
    run_notification_processing,
)

from app.services.simulator_service import (
    get_simulator_config,
    run_simulation_tick,
)

from app.services.procurement_service import (
    approve_request,
    cancel_request,
    get_latest_procurement_run,
    get_procurement_request,
    get_request_history,
    list_procurement_requests,
    reject_request,
    run_procurement,
)

from ml.prediction.rul_predictor import predict_rul



app = FastAPI(
    title="SmartFleet API",
    description="Agentic AI Predictive Maintenance System",
    version="1.0.0"
)


@app.get("/")
def root():

    return {
        "message": "SmartFleet API is running"
    }


@app.get("/db-test")
def database_test(
    db: Session = Depends(get_db)
):

    db.execute(text("SELECT 1"))

    return {
        "status": "success",
        "message": "Database connection successful"
    }


@app.post("/vehicles")
def create_vehicle(
    vehicle: VehicleCreate,
    db: Session = Depends(get_db)
):

    existing_vehicle = (
        db.query(Vehicle)
        .filter(Vehicle.vehicle_id == vehicle.vehicle_id)
        .first()
    )
    if existing_vehicle:
        raise HTTPException(
            status_code=400,
            detail=f"Vehicle with vehicle_id '{vehicle.vehicle_id}' already exists"
        )

    new_vehicle = Vehicle(
        vehicle_id=vehicle.vehicle_id,
        vehicle_model=vehicle.vehicle_model,
        manufacture_year=vehicle.manufacture_year,
        mileage=vehicle.mileage
    )

    db.add(new_vehicle)

    db.commit()

    db.refresh(new_vehicle)

    return {
        "message": "Vehicle created successfully",
        "vehicle": {
            "id": new_vehicle.id,
            "vehicle_id": new_vehicle.vehicle_id,
            "vehicle_model": new_vehicle.vehicle_model,
            "manufacture_year": new_vehicle.manufacture_year,
            "mileage": new_vehicle.mileage
        }
    }


@app.post("/components")
def create_component(
    component: ComponentCreate,
    db: Session = Depends(get_db)
):

    vehicle = db.query(Vehicle).filter(Vehicle.id == component.vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail=f"Vehicle with id {component.vehicle_id} not found")

    if component.component_serial_number:
        existing_component = (
            db.query(Component)
            .filter(Component.component_serial_number == component.component_serial_number)
            .first()
        )
        if existing_component:
            raise HTTPException(
                status_code=400,
                detail=f"Component with serial number '{component.component_serial_number}' already exists"
            )

    new_component = Component(
        vehicle_id=component.vehicle_id,
        component_type=component.component_type,
        component_serial_number=component.component_serial_number,
        current_status=component.current_status
    )

    db.add(new_component)

    db.commit()

    db.refresh(new_component)

    return {
        "message": "Component created successfully",
        "component": {
            "id": new_component.id,
            "vehicle_id": new_component.vehicle_id,
            "component_type": new_component.component_type,
            "component_serial_number": new_component.component_serial_number,
            "current_status": new_component.current_status
        }
    }


@app.get("/vehicles")
def get_vehicles(
    db: Session = Depends(get_db)
):

    return db.query(Vehicle).all()


@app.get("/components")
def get_components(
    db: Session = Depends(get_db)
):

    return db.query(Component).all()


@app.post("/sensor-readings")
def create_sensor_reading(
    reading: SensorReadingCreate,
    db: Session = Depends(get_db)
):

    vehicle = db.query(Vehicle).filter(Vehicle.id == reading.vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail=f"Vehicle with id {reading.vehicle_id} not found")

    component = db.query(Component).filter(Component.id == reading.component_id).first()
    if not component:
        raise HTTPException(status_code=404, detail=f"Component with id {reading.component_id} not found")

    new_reading = SensorReading(
        vehicle_id=reading.vehicle_id,
        component_id=reading.component_id,
        temperature=reading.temperature,
        thickness=reading.thickness,
        braking_frequency=reading.braking_frequency,
        mileage=reading.mileage
    )

    db.add(new_reading)

    db.commit()

    db.refresh(new_reading)

    return {
        "message": "Sensor reading stored successfully",
        "reading_id": new_reading.id
    }


@app.get("/sensor-readings")
def get_sensor_readings(
    vehicle_id: int = Query(None, description="Filter by vehicle ID"),
    component_id: int = Query(None, description="Filter by component ID"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of readings to return"),
    db: Session = Depends(get_db)
):

    if vehicle_id is not None:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=404, detail=f"Vehicle with id {vehicle_id} not found")

    if component_id is not None:
        component = db.query(Component).filter(Component.id == component_id).first()
        if not component:
            raise HTTPException(status_code=404, detail=f"Component with id {component_id} not found")

    if vehicle_id is not None and component_id is not None:
        if component.vehicle_id != vehicle_id:
            raise HTTPException(
                status_code=422,
                detail=f"Component {component_id} does not belong to vehicle {vehicle_id}"
            )

    query = db.query(SensorReading)
    if vehicle_id is not None:
        query = query.filter(SensorReading.vehicle_id == vehicle_id)
    if component_id is not None:
        query = query.filter(SensorReading.component_id == component_id)

    filtered = vehicle_id is not None or component_id is not None

    if filtered:
        readings = (
            query.order_by(SensorReading.timestamp.desc())
            .limit(limit)
            .all()
        )
        readings.reverse()  # chronological order for charts
        return readings

    readings = (
        query.order_by(SensorReading.timestamp.desc())
        .limit(limit)
        .all()
    )
    return readings

@app.post(
    "/digital-twin/update/{vehicle_id}/{component_id}"
)
def update_digital_twin(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):

    # ---------------------------------------
    # Get latest sensor reading
    # ---------------------------------------

    latest_reading = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id == vehicle_id,
            SensorReading.component_id == component_id
        )
        .order_by(
            SensorReading.timestamp.desc()
        )
        .first()
    )

    if not latest_reading:

        return {
            "error": "No sensor data found"
        }

    # ---------------------------------------
    # Calculate health
    # ---------------------------------------

    health_score = calculate_health_score(
        latest_reading.thickness,
        latest_reading.temperature,
        latest_reading.braking_frequency
    )

    # ---------------------------------------
    # Determine status
    # ---------------------------------------

    status = determine_status(
        health_score
    )

    # ---------------------------------------
    # Calculate degradation rate (mm/km)
    # ---------------------------------------

    degradation_rate = 0.0

    earlier_reading = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id == vehicle_id,
            SensorReading.component_id == component_id,
            SensorReading.thickness > latest_reading.thickness
        )
        .order_by(
            SensorReading.timestamp.desc()
        )
        .first()
    )

    if earlier_reading and latest_reading.mileage > earlier_reading.mileage:

        mileage_difference = (
            latest_reading.mileage -
            earlier_reading.mileage
        )

        degradation_rate = calculate_degradation_rate(
            earlier_reading.thickness,
            latest_reading.thickness,
            mileage_difference
        )

    else:

        first_reading = (
            db.query(SensorReading)
            .filter(
                SensorReading.vehicle_id == vehicle_id,
                SensorReading.component_id == component_id
            )
            .order_by(
                SensorReading.timestamp.asc()
            )
            .first()
        )

        if first_reading and first_reading.id != latest_reading.id and latest_reading.mileage > first_reading.mileage:

            mileage_difference = (
                latest_reading.mileage -
                first_reading.mileage
            )

            degradation_rate = calculate_degradation_rate(
                10.0,
                latest_reading.thickness,
                mileage_difference
            )

    # ---------------------------------------
    # Create new Digital Twin state
    # ---------------------------------------

    new_state = DigitalTwinState(

        vehicle_id=vehicle_id,

        component_id=component_id,

        health_score=health_score,

        degradation_rate=degradation_rate,

        current_temperature=
            latest_reading.temperature,

        current_thickness=
            latest_reading.thickness,

        current_braking_frequency=
            latest_reading.braking_frequency,

        current_mileage=
            latest_reading.mileage,

        status=status,

        last_updated=datetime.utcnow()
    )

    db.add(new_state)

    db.commit()

    db.refresh(new_state)

    # ---------------------------------------
    # Return Digital Twin state
    # ---------------------------------------

    return {

        "message":
            "Digital Twin updated successfully",

        "digital_twin": {

            "vehicle_id":
                vehicle_id,

            "component_id":
                component_id,

            "health_score":
                health_score,

            "degradation_rate":
                degradation_rate,

            "temperature":
                latest_reading.temperature,

            "thickness":
                latest_reading.thickness,

            "braking_frequency":
                latest_reading.braking_frequency,

            "mileage":
                latest_reading.mileage,

            "status":
                status
        }
    }

@app.get(
    "/digital-twin/{vehicle_id}/{component_id}"
)
def get_digital_twin(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):

    state = (
        db.query(DigitalTwinState)
        .filter(
            DigitalTwinState.vehicle_id == vehicle_id,
            DigitalTwinState.component_id == component_id
        )
        .order_by(
            DigitalTwinState.last_updated.desc()
        )
        .first()
    )

    if not state:

        return {
            "error":
                "Digital Twin state not found"
        }

    return {

        "vehicle_id":
            state.vehicle_id,

        "component_id":
            state.component_id,

        "health_score":
            state.health_score,

        "degradation_rate":
            state.degradation_rate,

        "temperature":
            state.current_temperature,

        "thickness":
            state.current_thickness,

        "braking_frequency":
            state.current_braking_frequency,

        "mileage":
            state.current_mileage,

        "status":
            state.status,

        "last_updated":
            state.last_updated
    }

@app.post(
    "/predict-rul/{vehicle_id}/{component_id}"
)
def predict_vehicle_rul(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):

    # ---------------------------------------
    # Get latest sensor reading
    # ---------------------------------------

    latest_reading = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id == vehicle_id,
            SensorReading.component_id == component_id
        )
        .order_by(
            SensorReading.timestamp.desc()
        )
        .first()
    )

    if not latest_reading:

        return {
            "error":
                "No sensor data found"
        }

    # ---------------------------------------
    # Predict RUL
    # ---------------------------------------

    rul = predict_rul(

        temperature=
            latest_reading.temperature,

        thickness=
            latest_reading.thickness,

        braking_frequency=
            latest_reading.braking_frequency,

        mileage=
            latest_reading.mileage
    )

    # ---------------------------------------
    # Store prediction
    # ---------------------------------------

    prediction = RULPrediction(

        vehicle_id=
            vehicle_id,

        component_id=
            component_id,

        predicted_rul=
            rul,

        model_name=
            "RandomForest"
    )

    db.add(prediction)

    db.commit()

    db.refresh(prediction)

    # ---------------------------------------
    # Return result
    # ---------------------------------------

    return {

        "vehicle_id":
            vehicle_id,

        "component_id":
            component_id,

        "predicted_rul_days":
            rul,

        "model":
            "RandomForest",

        "prediction_id":
            prediction.id
    }

@app.post(
    "/predict-rul-uncertainty/{vehicle_id}/{component_id}"
)
def predict_rul_uncertainty(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):

    # ---------------------------------------
    # Get latest sensor reading
    # ---------------------------------------

    latest_reading = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id == vehicle_id,
            SensorReading.component_id == component_id
        )
        .order_by(
            SensorReading.timestamp.desc()
        )
        .first()
    )

    if not latest_reading:

        return {
            "error":
                "No sensor data found"
        }

    # ---------------------------------------
    # Predict RUL + uncertainty
    # ---------------------------------------

    result = (
        predict_rul_with_uncertainty(

            temperature=
                latest_reading.temperature,

            thickness=
                latest_reading.thickness,

            braking_frequency=
                latest_reading.braking_frequency,

            mileage=
                latest_reading.mileage
        )
    )

    # ---------------------------------------
    # Save result
    # ---------------------------------------

    uncertainty_record = RULUncertainty(

        vehicle_id=
            vehicle_id,

        component_id=
            component_id,

        predicted_rul=
            result["predicted_rul"],

        uncertainty=
            result["uncertainty"],

        lower_bound=
            result["lower_bound"],

        upper_bound=
            result["upper_bound"]
    )

    db.add(
        uncertainty_record
    )

    db.commit()

    db.refresh(
        uncertainty_record
    )

    # ---------------------------------------
    # Return result
    # ---------------------------------------

    return {

        "vehicle_id":
            vehicle_id,

        "component_id":
            component_id,

        "predicted_rul_days":
            result["predicted_rul"],

        "uncertainty_days":
            result["uncertainty"],

        "rul_lower_bound":
            result["lower_bound"],

        "rul_upper_bound":
            result["upper_bound"],

        "individual_predictions":
            result[
                "individual_predictions"
            ],

        "uncertainty_id":
            uncertainty_record.id
    }


@app.post(
    "/predict-lstm/{vehicle_id}/{component_id}"
)
def predict_lstm(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):

    # ---------------------------------------
    # Get sensor readings
    # ---------------------------------------

    readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id
            == vehicle_id,

            SensorReading.component_id
            == component_id
        )
        .order_by(
            SensorReading.timestamp.desc()
        )
        .limit(20)
        .all()
    )

    # ---------------------------------------
    # Check enough readings
    # ---------------------------------------

    if len(readings) < 20:

        raise HTTPException(

            status_code=400,

            detail=(
                "At least 20 sensor readings "
                "are required for LSTM prediction."
            )
        )

    # ---------------------------------------
    # LSTM + MC Dropout
    # ---------------------------------------

    result = (
        predict_from_sensor_readings(
            readings
        )
    )

    # ---------------------------------------
    # Save prediction to database
    # ---------------------------------------

    uncertainty_record = RULUncertainty(
        vehicle_id=vehicle_id,
        component_id=component_id,
        predicted_rul=result["predicted_rul"],
        uncertainty=result["uncertainty"],
        lower_bound=result["lower_bound"],
        upper_bound=result["upper_bound"],
        model_name="LSTM",
        uncertainty_method="Monte Carlo Dropout"
    )

    db.add(uncertainty_record)
    db.commit()
    db.refresh(uncertainty_record)

    # ---------------------------------------
    # Return result
    # ---------------------------------------

    return {

        "prediction_id":
            uncertainty_record.id,

        "vehicle_id":
            vehicle_id,

        "component_id":
            component_id,

        "model":
            "LSTM",

        "uncertainty_method":
            "Monte Carlo Dropout",

        "predicted_rul_days":
            result["predicted_rul"],

        "uncertainty_days":
            result["uncertainty"],

        "lower_bound_days":
            result["lower_bound"],

        "upper_bound_days":
            result["upper_bound"],

        "mc_samples":
            result["mc_samples"]
    }


@app.post(
    "/explain-lstm/{vehicle_id}/{component_id}"
)
def explain_lstm_prediction_endpoint(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):

    # ---------------------------------------
    # Get sensor readings
    # ---------------------------------------

    readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id
            == vehicle_id,

            SensorReading.component_id
            == component_id
        )
        .order_by(
            SensorReading.timestamp.desc()
        )
        .limit(20)
        .all()
    )

    # ---------------------------------------
    # Check enough readings
    # ---------------------------------------

    if len(readings) < 20:

        raise HTTPException(

            status_code=400,

            detail=(
                "At least 20 sensor readings "
                "are required for LSTM prediction."
            )
        )

    # ---------------------------------------
    # Convert database objects to sequence format
    # ---------------------------------------

    sequence = []

    for reading in readings:

        sequence.append({

            "temperature":
                reading.temperature,

            "thickness":
                reading.thickness,

            "braking_frequency":
                reading.braking_frequency,

            "mileage":
                reading.mileage
        })

    # ---------------------------------------
    # Get LSTM prediction and SHAP explanation
    # ---------------------------------------

    explanation_result = explain_lstm_prediction(sequence)

    # ---------------------------------------
    # Return explanation with prediction
    # ---------------------------------------

    return {

        "vehicle_id":
            vehicle_id,

        "component_id":
            component_id,

        "predicted_rul_days":
            explanation_result["predicted_rul"],

        "explanation":
            explanation_result["explanation"],

        "most_influential_feature":
            explanation_result["most_influential_feature"]
    }


@app.post(
    "/failure-probability/{vehicle_id}/{component_id}"
)
def predict_failure_probability_endpoint(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):
    # ---------------------------------------
    # Get latest RUL uncertainty record
    # ---------------------------------------
    latest_uncertainty = (
        db.query(RULUncertainty)
        .filter(
            RULUncertainty.vehicle_id == vehicle_id,
            RULUncertainty.component_id == component_id
        )
        .order_by(
            RULUncertainty.prediction_timestamp.desc()
        )
        .first()
    )

    if not latest_uncertainty:
        return {
            "error": "No RUL uncertainty record found for this vehicle/component"
        }

    # ---------------------------------------
    # Validate vehicle and component exist
    # ---------------------------------------
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(
            status_code=404,
            detail=f"Vehicle with id {vehicle_id} not found"
        )

    component = db.query(Component).filter(Component.id == component_id).first()
    if not component:
        raise HTTPException(
            status_code=404,
            detail=f"Component with id {component_id} not found"
        )

    # ---------------------------------------
    # Extract predicted RUL and uncertainty
    # ---------------------------------------
    predicted_rul = latest_uncertainty.predicted_rul
    uncertainty = latest_uncertainty.uncertainty

    # ---------------------------------------
    # Calculate failure probability
    # ---------------------------------------
    failure_result = predict_failure_probability(
        predicted_rul=predicted_rul,
        uncertainty=uncertainty
    )

    failure_probability = failure_result["failure_probability"]
    risk_level = failure_result["risk_level"]

    # ---------------------------------------
    # Store failure probability record
    # ---------------------------------------
    failure_record = FailureProbability(
        vehicle_id=vehicle_id,
        component_id=component_id,
        predicted_rul=predicted_rul,
        uncertainty=uncertainty,
        failure_probability=failure_probability,
        risk_level=risk_level
    )

    db.add(failure_record)
    db.commit()
    db.refresh(failure_record)

    # ---------------------------------------
    # Return result
    # ---------------------------------------
    return {
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        "predicted_rul": predicted_rul,
        "uncertainty": uncertainty,
        "failure_probability": failure_probability,
        "risk_level": risk_level,
        "created_at": failure_record.created_at
    }


@app.post(
    "/health-assessment/{vehicle_id}/{component_id}"
)
def health_assessment_endpoint(
    vehicle_id: int,
    component_id: int,
    db: Session = Depends(get_db)
):
    return assess_vehicle_component(
        db=db,
        vehicle_id=vehicle_id,
        component_id=component_id
    )


@app.post(
    "/maintenance-schedule/run"
)
def run_maintenance_schedule(
    stale_seconds: int = Query(600, ge=1, description="Assessment age limit in seconds"),
    grace_seconds: int = Query(120, ge=0, description="Grace period for newer sensor data"),
    db: Session = Depends(get_db)
):
    return run_fleet_schedule(
        db=db,
        stale_seconds=stale_seconds,
        grace_seconds=grace_seconds
    )


@app.get(
    "/maintenance-schedule/latest"
)
def get_latest_maintenance_schedule(
    db: Session = Depends(get_db)
):
    return get_latest_schedule(db=db)


@app.get(
    "/maintenance-schedule/{vehicle_id}/{component_id}"
)
def get_maintenance_recommendations(
    vehicle_id: int,
    component_id: int,
    history: bool = Query(False, description="Return full recommendation history"),
    db: Session = Depends(get_db)
):
    return get_pair_recommendations(
        db=db,
        vehicle_id=vehicle_id,
        component_id=component_id,
        history=history
    )


@app.patch(
    "/maintenance-schedule/{recommendation_id}/status"
)
def update_maintenance_recommendation_status(
    recommendation_id: int,
    payload: RecommendationStatusUpdate,
    db: Session = Depends(get_db)
):
    return update_recommendation_status(
        db=db,
        recommendation_id=recommendation_id,
        new_status=payload.status
    )


@app.post(
    "/cost-forecast/run"
)
def run_cost_forecast_endpoint(
    scenario: str = Query("expected", description="optimistic | expected | conservative"),
    horizons: str = Query("30,60,90", description="Comma-separated subset of 30,60,90"),
    stale_seconds: int = Query(600, ge=1),
    grace_seconds: int = Query(120, ge=0),
    db: Session = Depends(get_db)
):
    horizon_list = [int(h.strip()) for h in horizons.split(",") if h.strip()]
    return run_cost_forecast(
        db=db,
        scenario=scenario,
        horizons=horizon_list,
        stale_seconds=stale_seconds,
        grace_seconds=grace_seconds,
    )


@app.get(
    "/cost-forecast/latest"
)
def get_latest_cost_forecast(
    scenario: str = Query(None, description="Filter by scenario"),
    horizon: int = Query(None, description="Filter events to this horizon"),
    db: Session = Depends(get_db)
):
    return get_latest_forecast(
        db=db,
        scenario=scenario,
        horizon=horizon,
    )


@app.get(
    "/cost-forecast/history"
)
def get_cost_forecast_history(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return get_forecast_history(db=db, limit=limit)


@app.get(
    "/cost-forecast/{vehicle_id}"
)
def get_vehicle_cost_forecast(
    vehicle_id: int,
    scenario: str = Query(None, description="Filter by scenario"),
    horizon: int = Query(90, description="Filter events to this horizon"),
    db: Session = Depends(get_db)
):
    return get_vehicle_forecast(
        db=db,
        vehicle_id=vehicle_id,
        scenario=scenario,
        horizon=horizon,
    )


@app.post(
    "/vendor-optimization/run"
)
def run_vendor_optimization_endpoint(
    db: Session = Depends(get_db)
):
    return run_vendor_optimization(db=db)


@app.get(
    "/vendor-optimization/latest"
)
def get_latest_vendor_optimization(
    db: Session = Depends(get_db)
):
    return get_latest_vendor_schedule(db=db)


@app.get(
    "/vendor-optimization/{vehicle_id}/{component_id}"
)
def get_vendor_recommendations(
    vehicle_id: int,
    component_id: int,
    history: bool = Query(False, description="Return full recommendation history"),
    db: Session = Depends(get_db)
):
    return get_pair_vendor_recommendations(
        db=db,
        vehicle_id=vehicle_id,
        component_id=component_id,
        history=history
    )


@app.get(
    "/vendor-optimization/history"
)
def get_vendor_optimization_history(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    return get_vendor_history(db=db, limit=limit)


@app.post(
    "/procurement-requests/run"
)
def run_procurement_requests(
    db: Session = Depends(get_db)
):
    return run_procurement(db=db)


@app.get(
    "/procurement-requests/latest"
)
def get_latest_procurement_requests(
    db: Session = Depends(get_db)
):
    return get_latest_procurement_run(db=db)


@app.get(
    "/procurement-requests/{request_id}"
)
def get_procurement_request_by_id(
    request_id: str,
    db: Session = Depends(get_db)
):
    return get_procurement_request(db=db, request_id=request_id)


@app.get(
    "/procurement-requests"
)
def list_procurement_requests_endpoint(
    vehicle_id: int = Query(None),
    component_id: int = Query(None),
    status: str = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    return list_procurement_requests(
        db=db, vehicle_id=vehicle_id, component_id=component_id,
        status=status, limit=limit
    )


@app.get(
    "/procurement-requests/{request_id}/history"
)
def get_procurement_request_history(
    request_id: str,
    db: Session = Depends(get_db)
):
    return get_request_history(db=db, request_id=request_id)


@app.patch(
    "/procurement-requests/{request_id}/approve"
)
def approve_procurement_request(
    request_id: str,
    payload: ProcurementApprovalRequest,
    db: Session = Depends(get_db)
):
    return approve_request(
        db=db, request_id=request_id, reason=payload.reason,
        approved_by=payload.approved_by
    )


@app.patch(
    "/procurement-requests/{request_id}/reject"
)
def reject_procurement_request(
    request_id: str,
    payload: ProcurementRejectionRequest,
    db: Session = Depends(get_db)
):
    return reject_request(db=db, request_id=request_id, reason=payload.reason)


@app.patch(
    "/procurement-requests/{request_id}/cancel"
)
def cancel_procurement_request(
    request_id: str,
    payload: ProcurementCancellationRequest,
    db: Session = Depends(get_db)
):
    return cancel_request(db=db, request_id=request_id, reason=payload.reason)


@app.post(
    "/notifications/process"
)
def process_notifications(
    vehicle_id: int = Query(None),
    component_id: int = Query(None),
    db: Session = Depends(get_db)
):
    return run_notification_processing(db=db, vehicle_id=vehicle_id, component_id=component_id)


@app.get(
    "/notifications/latest"
)
def get_latest_notifications_endpoint(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    unread_only: bool = Query(False),
    category: str = Query(None),
    severity: str = Query(None),
    vehicle_id: int = Query(None),
    component_id: int = Query(None),
    db: Session = Depends(get_db)
):
    return get_latest_notifications(
        db=db, limit=limit, offset=offset, unread_only=unread_only,
        category=category, severity=severity, vehicle_id=vehicle_id,
        component_id=component_id
    )


@app.get(
    "/notifications/summary"
)
def get_notifications_summary(
    db: Session = Depends(get_db)
):
    return get_notification_summary(db=db)


@app.get(
    "/notifications/history"
)
def get_notifications_history(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db)
):
    return get_notification_history(db=db, limit=limit)


@app.get(
    "/notifications/{notification_id}"
)
def get_notification_by_id(
    notification_id: str,
    db: Session = Depends(get_db)
):
    return get_notification(db=db, notification_id=notification_id)


@app.patch(
    "/notifications/{notification_id}/read"
)
def read_notification(
    notification_id: str,
    db: Session = Depends(get_db)
):
    return mark_read(db=db, notification_id=notification_id)


@app.patch(
    "/notifications/{notification_id}/acknowledge"
)
def acknowledge_notification(
    notification_id: str,
    db: Session = Depends(get_db)
):
    return mark_acknowledged(db=db, notification_id=notification_id)


@app.patch(
    "/notifications/{notification_id}/resolve"
)
def resolve_notification_endpoint(
    notification_id: str,
    payload: NotificationResolveRequest,
    db: Session = Depends(get_db)
):
    return resolve_notification(db=db, notification_id=notification_id, reason=payload.reason)


@app.patch(
    "/notifications/{notification_id}/dismiss"
)
def dismiss_notification_endpoint(
    notification_id: str,
    payload: NotificationDismissRequest = None,
    db: Session = Depends(get_db)
):
    reason = payload.reason if payload else None
    return dismiss_notification(db=db, notification_id=notification_id, reason=reason)


@app.get(
    "/rul-uncertainty/{vehicle_id}/{component_id}"
)
def get_rul_uncertainty(
    vehicle_id: int,
    component_id: int,
    limit: int = Query(1, ge=1, le=100),
    db: Session = Depends(get_db)
):
    component = db.query(Component).filter(Component.id == component_id).first()
    if not component:
        raise HTTPException(status_code=404, detail=f"Component with id {component_id} not found")
    if component.vehicle_id != vehicle_id:
        raise HTTPException(status_code=422, detail=f"Component {component_id} does not belong to vehicle {vehicle_id}")

    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail=f"Vehicle with id {vehicle_id} not found")

    rows = (
        db.query(RULUncertainty)
        .filter(RULUncertainty.vehicle_id == vehicle_id,
                RULUncertainty.component_id == component_id)
        .order_by(RULUncertainty.prediction_timestamp.desc())
        .limit(limit)
        .all()
    )
    return rows


@app.get(
    "/failure-probability/{vehicle_id}/{component_id}"
)
def get_failure_probability(
    vehicle_id: int,
    component_id: int,
    limit: int = Query(1, ge=1, le=100),
    db: Session = Depends(get_db)
):
    component = db.query(Component).filter(Component.id == component_id).first()
    if not component:
        raise HTTPException(status_code=404, detail=f"Component with id {component_id} not found")
    if component.vehicle_id != vehicle_id:
        raise HTTPException(status_code=422, detail=f"Component {component_id} does not belong to vehicle {vehicle_id}")

    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail=f"Vehicle with id {vehicle_id} not found")

    rows = (
        db.query(FailureProbability)
        .filter(FailureProbability.vehicle_id == vehicle_id,
                FailureProbability.component_id == component_id)
        .order_by(FailureProbability.created_at.desc())
        .limit(limit)
        .all()
    )
    return rows


@app.get(
    "/health-assessments/{vehicle_id}/{component_id}"
)
def get_health_assessments(
    vehicle_id: int,
    component_id: int,
    limit: int = Query(1, ge=1, le=100),
    db: Session = Depends(get_db)
):
    component = db.query(Component).filter(Component.id == component_id).first()
    if not component:
        raise HTTPException(status_code=404, detail=f"Component with id {component_id} not found")
    if component.vehicle_id != vehicle_id:
        raise HTTPException(status_code=422, detail=f"Component {component_id} does not belong to vehicle {vehicle_id}")

    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail=f"Vehicle with id {vehicle_id} not found")

    rows = (
        db.query(HealthAssessment)
        .filter(HealthAssessment.vehicle_id == vehicle_id,
                HealthAssessment.component_id == component_id)
        .order_by(HealthAssessment.created_at.desc())
        .limit(limit)
        .all()
    )
    return rows


@app.get(
    "/simulator/config"
)
def get_simulator_configuration():
    try:
        return get_simulator_config()
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post(
    "/simulator/tick"
)
def simulator_tick(
    payload: SimulatorTickRequest,
    db: Session = Depends(get_db)
):
    return run_simulation_tick(
        db=db,
        vehicle_id=payload.vehicle_id,
        component_id=payload.component_id,
        profile=payload.profile,
        scenario=payload.scenario,
        seed=payload.seed
    )
