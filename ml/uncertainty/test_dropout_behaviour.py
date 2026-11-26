import joblib
import numpy as np
import pandas as pd

from tensorflow.keras.models import load_model


import os

MODEL_PATH = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "../models/lstm_rul_model.keras"
    )
)

SCALER_PATH = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "../models/lstm_scaler.pkl"
    )
)



FEATURES = [
    "temperature",
    "thickness",
    "braking_frequency",
    "mileage"
]


model = load_model(
    MODEL_PATH
)

scaler = joblib.load(
    SCALER_PATH
)


sequence = []

for i in range(20):

    sequence.append({

        "temperature":
            80 + i * 0.2,

        "thickness":
            8.5 - i * 0.03,

        "braking_frequency":
            15,

        "mileage":
            25000 + i * 50
    })


df = pd.DataFrame(
    sequence
)

scaled = scaler.transform(
    df[FEATURES]
)

X = np.array(
    [scaled]
)


# ---------------------------------------
# Normal prediction
# ---------------------------------------

normal_predictions = []

for _ in range(10):

    prediction = model.predict(
        X,
        verbose=0
    )[0][0]

    normal_predictions.append(
        float(prediction)
    )


# ---------------------------------------
# MC Dropout prediction
# ---------------------------------------

mc_predictions = []

for _ in range(10):

    prediction = model(
        X,
        training=True
    ).numpy()[0][0]

    mc_predictions.append(
        float(prediction)
    )


print()
print("NORMAL PREDICTIONS")
print("------------------")

for p in normal_predictions:

    print(
        f"{p:.4f}"
    )


print()
print("MC DROPOUT PREDICTIONS")
print("----------------------")

for p in mc_predictions:

    print(
        f"{p:.4f}"
    )


print()
print(
    "Normal std:",
    np.std(
        normal_predictions
    )
)

print(
    "MC Dropout std:",
    np.std(
        mc_predictions
    )
)