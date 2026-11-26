import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score


# ---------------------------------------
# Load dataset
# ---------------------------------------

DATA_FILE = (
    "ml/data/brake_pad_training_data.csv"
)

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
# Train / test split
# ---------------------------------------

X_train, X_test, y_train, y_test = (
    train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42
    )
)


# ---------------------------------------
# Create model
# ---------------------------------------

model = RandomForestRegressor(
    n_estimators=200,
    random_state=42
)


# ---------------------------------------
# Train
# ---------------------------------------

print("Training RUL model...")

model.fit(
    X_train,
    y_train
)


# ---------------------------------------
# Evaluate
# ---------------------------------------

predictions = model.predict(
    X_test
)

mae = mean_absolute_error(
    y_test,
    predictions
)

r2 = r2_score(
    y_test,
    predictions
)


print()
print("Model evaluation")
print("----------------")
print(f"MAE : {mae:.2f} days")
print(f"R²  : {r2:.3f}")


# ---------------------------------------
# Save model
# ---------------------------------------

joblib.dump(
    model,
    "ml/models/rul_model.pkl"
)

print()
print(
    "Model saved to ml/models/rul_model.pkl"
)