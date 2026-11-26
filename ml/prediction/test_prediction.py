import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from ml.prediction.rul_predictor import predict_rul


rul = predict_rul(
    temperature=82,
    thickness=8.2,
    braking_frequency=18,
    mileage=25000
)


print(
    f"Predicted RUL: {rul} days"
)