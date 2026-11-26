import os
import joblib

import numpy as np
import pandas as pd
import tensorflow as tf

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import MinMaxScaler

from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import (
    LSTM,
    Dense,
    Dropout
)
from tensorflow.keras.callbacks import (
    EarlyStopping
)


# ---------------------------------------
# Configuration
# ---------------------------------------

DATA_FILE = (
    "ml/data/brake_pad_training_data.csv"
)

MODEL_FILE = (
    "ml/models/lstm_rul_model.keras"
)

SEQUENCE_LENGTH = 20


FEATURES = [
    "temperature",
    "thickness",
    "braking_frequency",
    "mileage"
]


# ---------------------------------------
# Load data
# ---------------------------------------

df = pd.read_csv(
    DATA_FILE
)

df = df.sort_values(
    ["run_id", "time_step"]
)


# ---------------------------------------
# Split by RUN
# ---------------------------------------
# Very important:
# We don't want readings from the same
# degradation run in both train and test.

run_ids = df["run_id"].unique()

train_runs, test_runs = train_test_split(
    run_ids,
    test_size=0.2,
    random_state=42
)


train_df = df[
    df["run_id"].isin(train_runs)
].copy()

test_df = df[
    df["run_id"].isin(test_runs)
].copy()


# ---------------------------------------
# Feature scaling
# ---------------------------------------

scaler = MinMaxScaler()

train_df[FEATURES] = scaler.fit_transform(
    train_df[FEATURES]
)

# Save the scaler so the same scaling
# can be used during prediction

os.makedirs(
    "ml/models",
    exist_ok=True
)

joblib.dump(
    scaler,
    "ml/models/lstm_scaler.pkl"
)

test_df[FEATURES] = scaler.transform(
    test_df[FEATURES]
)


# ---------------------------------------
# Create sequences
# ---------------------------------------

def create_sequences(data):

    X = []
    y = []

    for run_id, group in data.groupby(
        "run_id"
    ):

        group = group.sort_values(
            "time_step"
        )

        features = group[
            FEATURES
        ].values

        rul_values = group[
            "rul"
        ].values

        for i in range(
            SEQUENCE_LENGTH,
            len(group)
        ):

            sequence = features[
                i - SEQUENCE_LENGTH:i
            ]

            target_rul = rul_values[i]

            X.append(
                sequence
            )

            y.append(
                target_rul
            )

    return (
        np.array(X),
        np.array(y)
    )


X_train, y_train = create_sequences(
    train_df
)

X_test, y_test = create_sequences(
    test_df
)


print(
    "Training shape:",
    X_train.shape
)

print(
    "Training target:",
    y_train.shape
)

print(
    "Testing shape:",
    X_test.shape
)

print(
    "Testing target:",
    y_test.shape
)


# ---------------------------------------
# Build LSTM
# ---------------------------------------

model = Sequential([

    LSTM(
        64,
        return_sequences=True,
        input_shape=(
            SEQUENCE_LENGTH,
            len(FEATURES)
        )
    ),

    Dropout(
        0.2
    ),

    LSTM(
        32
    ),

    Dropout(
        0.2
    ),

    Dense(
        16,
        activation="relu"
    ),

    Dense(
        1
    )
])


# ---------------------------------------
# Compile
# ---------------------------------------

model.compile(

    optimizer="adam",

    loss="mse",

    metrics=["mae"]
)


model.summary()


# ---------------------------------------
# Early stopping
# ---------------------------------------

early_stopping = EarlyStopping(

    monitor="val_loss",

    patience=10,

    restore_best_weights=True
)


# ---------------------------------------
# Train
# ---------------------------------------

history = model.fit(

    X_train,

    y_train,

    validation_split=0.2,

    epochs=100,

    batch_size=32,

    callbacks=[
        early_stopping
    ],

    verbose=1
)


# ---------------------------------------
# Evaluate
# ---------------------------------------

loss, mae = model.evaluate(
    X_test,
    y_test,
    verbose=0
)


print()
print(
    "LSTM Test MAE:",
    mae
)


# ---------------------------------------
# Save model
# ---------------------------------------

os.makedirs(
    "ml/models",
    exist_ok=True
)

model.save(
    MODEL_FILE
)

print()
print(
    f"Model saved to {MODEL_FILE}"
)