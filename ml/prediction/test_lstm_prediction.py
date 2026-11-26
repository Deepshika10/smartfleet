import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))



from ml.prediction.lstm_rul_predictor import (
    predict_rul
)


# ---------------------------------------
# Create 20 sensor readings
# ---------------------------------------

sequence = []

for i in range(20):

    sequence.append({

        "temperature":
            75 + i * 0.3,

        "thickness":
            8.5 - i * 0.025,

        "braking_frequency":
            15 + (i % 4),

        "mileage":
            25000 + i * 50
    })


# ---------------------------------------
# Predict RUL
# ---------------------------------------

rul = predict_rul(
    sequence
)


print()
print("==============================")
print("LSTM RUL PREDICTION")
print("==============================")

print(
    f"Predicted RUL: {rul:.2f} days"
)