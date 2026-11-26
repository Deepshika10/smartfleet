from app.database.database import SessionLocal
from app.main import predict_vehicle_rul
db = SessionLocal()
try:
    res = predict_vehicle_rul(1, 1, db)
    print("Result:", res)
except Exception as e:
    import traceback
    traceback.print_exc()
finally:
    db.close()
