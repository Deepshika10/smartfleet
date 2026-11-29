import sys
import os

backend_dir = os.path.abspath(os.path.dirname(__file__))
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.database.database import Base, engine

from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.models.digital_twin import DigitalTwinState
from app.models.prediction import RULPrediction
from app.models.uncertainty import RULUncertainty
from app.models.failure_probability import FailureProbability
from app.models.health_assessment import HealthAssessment
from app.models.maintenance_recommendation import MaintenanceRecommendation
from app.models.cost_forecast import CostForecast
from app.models.vendor_recommendation import VendorRecommendation
from app.models.procurement_request import ProcurementRequest, ProcurementAuditEvent
from app.models.notification import Notification, NotificationRun

print("Creating database tables...")

Base.metadata.create_all(bind=engine)

print("Tables created successfully!")