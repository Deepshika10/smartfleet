import os
import joblib
import numpy as np
import pandas as pd


# ---------------------------------------
# Configuration
# ---------------------------------------

MODEL_DIR = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        '../models/uncertainty'
    )
)

NUMBER_OF_MODELS = 5


# ---------------------------------------
# Load ensemble models
# ---------------------------------------

models = []

for i in range(1, NUMBER_OF_MODELS + 1):

    model_path = os.path.join(
        MODEL_DIR,
        f"rul_model_{i}.pkl"
    )

    models.append(
        joblib.load(model_path)
    )


# ---------------------------------------
# Predict RUL with uncertainty
# ---------------------------------------

def predict_rul_with_uncertainty(
    temperature,
    thickness,
    braking_frequency,
    mileage
):

    input_data = pd.DataFrame([
        {
            "temperature": temperature,
            "thickness": thickness,
            "braking_frequency": braking_frequency,
            "mileage": mileage
        }
    ])

    # Collect predictions from each model
    individual_predictions = [
        float(round(max(0, model.predict(input_data)[0]), 2))
        for model in models
    ]

    predicted_rul = float(
        round(np.mean(individual_predictions), 2)
    )

    uncertainty = float(
        round(np.std(individual_predictions), 2)
    )

    lower_bound = float(
        round(max(0, predicted_rul - uncertainty), 2)
    )

    upper_bound = float(
        round(predicted_rul + uncertainty, 2)
    )

    return {
        "predicted_rul": predicted_rul,
        "uncertainty": uncertainty,
        "lower_bound": lower_bound,
        "upper_bound": upper_bound,
        "individual_predictions": individual_predictions
    }
