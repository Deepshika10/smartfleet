import pandas as pd
import joblib
import os

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor


# ---------------------------------------
# Configuration
# ---------------------------------------

DATA_FILE = (
    "ml/data/brake_pad_training_data.csv"
)

MODEL_DIR = "ml/models/uncertainty"

NUMBER_OF_MODELS = 5


# ---------------------------------------
# Load dataset
# ---------------------------------------

df = pd.read_csv(DATA_FILE)


# ---------------------------------------
# Features
# ---------------------------------------

features = [
    "temperature",
    "thickness",
    "braking_frequency",
    "mileage"
]

X = df[features]

y = df["rul"]


# ---------------------------------------
# Create model directory
# ---------------------------------------

os.makedirs(
    MODEL_DIR,
    exist_ok=True
)


# ---------------------------------------
# Train multiple models
# ---------------------------------------

for model_number in range(
    NUMBER_OF_MODELS
):

    print(
        f"Training uncertainty model "
        f"{model_number + 1}/{NUMBER_OF_MODELS}"
    )

    # Different random state
    # creates a different ensemble model

    X_train, X_test, y_train, y_test = (
        train_test_split(
            X,
            y,
            test_size=0.2,
            random_state=model_number + 1
        )
    )

    model = RandomForestRegressor(
        n_estimators=150,
        random_state=model_number + 100,
        n_jobs=-1
    )

    model.fit(
        X_train,
        y_train
    )

    model_path = (
        f"{MODEL_DIR}/"
        f"rul_model_{model_number + 1}.pkl"
    )

    joblib.dump(
        model,
        model_path
    )

    print(
        f"Saved: {model_path}"
    )


print()
print(
    "All uncertainty models trained successfully!"
)
