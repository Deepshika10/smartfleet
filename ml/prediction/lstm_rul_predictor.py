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


SEQUENCE_LENGTH = 20


model = load_model(
    MODEL_PATH
)

scaler = joblib.load(
    SCALER_PATH
)


def predict_rul(sequence):

    if len(sequence) != SEQUENCE_LENGTH:

        raise ValueError(
            f"Expected {SEQUENCE_LENGTH} "
            f"readings, got {len(sequence)}"
        )

    df = pd.DataFrame(
        sequence
    )

    df = df[FEATURES]

    scaled_data = scaler.transform(
        df
    )

    X = np.array(
        [scaled_data]
    )

    prediction = model.predict(
        X,
        verbose=0
    )

    rul = float(
        prediction[0][0]
    )

    return max(
        0,
        rul
    )