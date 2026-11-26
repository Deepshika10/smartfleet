import os
import joblib
import pandas as pd


MODEL_PATH = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__), 
        '../models/rul_model.pkl'
    )
)


model = joblib.load(
    MODEL_PATH
)


def predict_rul(
    temperature,
    thickness,
    braking_frequency,
    mileage
):

    input_data = pd.DataFrame([
        {
            "temperature":
                temperature,

            "thickness":
                thickness,

            "braking_frequency":
                braking_frequency,

            "mileage":
                mileage
        }
    ])

    prediction = model.predict(
        input_data
    )

    return float(
        round(
            max(0, prediction[0]),
            2
        )
    )