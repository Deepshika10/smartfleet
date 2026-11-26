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

MC_SAMPLES = 100


model = load_model(
    MODEL_PATH
)

scaler = joblib.load(
    SCALER_PATH
)


def predict_with_uncertainty(
    sequence
):

    if len(sequence) != SEQUENCE_LENGTH:

        raise ValueError(
            f"Expected "
            f"{SEQUENCE_LENGTH} readings"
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

    predictions = []

    # -----------------------------------
    # Monte Carlo sampling
    # -----------------------------------

    for _ in range(
        MC_SAMPLES
    ):

        prediction = model(
            X,
            training=True
        ).numpy()

        rul = float(
            prediction[0][0]
        )

        predictions.append(
            max(0, rul)
        )

    predictions = np.array(
        predictions
    )

    # -----------------------------------
    # Mean
    # -----------------------------------

    mean_rul = np.mean(
        predictions
    )

    # -----------------------------------
    # Standard deviation
    # -----------------------------------

    uncertainty = np.std(
        predictions
    )

    # -----------------------------------
    # Approximate 95% interval
    # -----------------------------------

    lower_bound = (
        mean_rul
        - 1.96 * uncertainty
    )

    upper_bound = (
        mean_rul
        + 1.96 * uncertainty
    )

    lower_bound = max(
        0,
        lower_bound
    )

    return {

        "predicted_rul":
            round(
                float(mean_rul),
                2
            ),

        "uncertainty":
            round(
                float(uncertainty),
                2
            ),

        "lower_bound":
            round(
                float(lower_bound),
                2
            ),

        "upper_bound":
            round(
                float(upper_bound),
                2
            ),

        "mc_samples":
            MC_SAMPLES
    }