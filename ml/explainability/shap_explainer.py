"""
SHAP Explainer for LSTM RUL Prediction Model.

This module provides explainability for the LSTM-based Remaining Useful Life (RUL)
prediction model using SHAP (SHapley Additive exPlanations) values.

The explainer uses GradientExplainer which is appropriate for TensorFlow/Keras models
and works well with sequential data like LSTM networks.
"""

import os
import numpy as np
import pandas as pd
import tensorflow as tf
import shap
import joblib
from typing import Dict, List, Union, Any

# Constants matching the existing LSTM implementation
FEATURES = [
    "temperature",
    "thickness",
    "braking_frequency",
    "mileage"
]

SEQUENCE_LENGTH = 20

# Paths to saved model and scaler (matching existing implementation)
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

# Global variables for model and scaler (loaded once for efficiency)
_model = None
_scaler = None
_explainer = None
_background_data = None


def _load_model_and_scaler():
    """Load the LSTM model and scaler if not already loaded."""
    global _model, _scaler

    if _model is None:
        _model = tf.keras.models.load_model(MODEL_PATH)

    if _scaler is None:
        _scaler = joblib.load(SCALER_PATH)


def _get_explainer():
    """Get or create the SHAP explainer."""
    global _explainer, _background_data

    if _explainer is None:
        _load_model_and_scaler()

        # Create background data for SHAP explainer
        # Using zeros as baseline - this represents no change from baseline
        # For LSTM, we need background data with shape (batch_size, sequence_length, n_features)
        _background_data = np.zeros((1, SEQUENCE_LENGTH, len(FEATURES)))

        # Use GradientExplainer which works well with TensorFlow/Keras models
        _explainer = shap.GradientExplainer(_model, _background_data)

    return _explainer


def explain_lstm_prediction(sequence: List[Dict[str, float]]) -> Dict[str, Any]:
    """
    Generate SHAP explanations for an LSTM RUL prediction.

    Args:
        sequence: List of dictionaries containing sensor readings for each time step.
                  Each dict should have keys: temperature, thickness, braking_frequency, mileage
                  Length should be SEQUENCE_LENGTH (20)

    Returns:
        Dictionary containing:
        - predicted_rul: The model's RUL prediction
        - explanation: Dictionary with feature names as keys and SHAP values as values
        - most_influential_feature: The feature with highest absolute SHAP value
        - shap_values: Raw SHAP values for detailed analysis (optional)

    Example:
        >>> sequence = [{'temperature': 25.0, 'thickness': 8.0, ...}] * 20
        >>> result = explain_lstm_prediction(sequence)
        >>> print(result['explanation'])
        {'temperature': -0.15, 'thickness': -0.42, 'braking_frequency': -0.08, 'mileage': -0.12}
    """
    # Validate input
    if len(sequence) != SEQUENCE_LENGTH:
        raise ValueError(
            f"Expected {SEQUENCE_LENGTH} sensor readings, got {len(sequence)}"
        )

    # Load model and scaler
    _load_model_and_scaler()

    # Convert sequence to DataFrame then to array for scaling
    df = pd.DataFrame(sequence)

    # Ensure features are in correct order
    df = df[FEATURES]

    # Scale the data using the existing scaler
    scaled_data = _scaler.transform(df.values)

    # Reshape for LSTM input: (1, sequence_length, n_features)
    X = scaled_data.reshape(1, SEQUENCE_LENGTH, len(FEATURES))

    # Get model prediction
    prediction = _model.predict(X, verbose=0)
    predicted_rul = float(max(0, prediction[0][0]))

    # Get SHAP explainer
    explainer = _get_explainer()

    # Calculate SHAP values
    # For GradientExplainer with TensorFlow models, we pass the input data
    shap_values = explainer.shap_values(X)

    # shap_values can be a list or array depending on the explainer and model output
    # For GradientExplainer with single output model, it's typically a list with one array
    # The array shape is (1, sequence_length, n_features, 1) for our case
    if isinstance(shap_values, list):
        shap_values = np.array(shap_values[0])  # Take first element if it's a list
    else:
        shap_values = np.array(shap_values)

    # Remove singleton dimensions if present
    # Shape should be (1, sequence_length, n_features) after squeezing
    shap_values = np.squeeze(shap_values)

    # Ensure we have the expected shape
    if len(shap_values.shape) == 3 and shap_values.shape[0] == 1:
        # Remove batch dimension
        shap_values = shap_values[0]  # Shape: (sequence_length, n_features)
    elif len(shap_values.shape) == 2:
        # Already in correct shape (sequence_length, n_features)
        pass
    else:
        raise ValueError(f"Unexpected SHAP values shape: {shap_values.shape}")

    # Aggregate SHAP values across time steps for each feature
    # We sum the SHAP values across the time dimension (axis=0)
    # This gives us the total contribution of each feature across all time steps
    feature_shap_values = np.sum(shap_values, axis=0)  # Shape: (n_features,)

    # Create explanation dictionary
    explanation = {}
    for i, feature in enumerate(FEATURES):
        explanation[feature] = float(feature_shap_values[i])

    # Determine most influential feature (highest absolute SHAP value)
    most_influential_idx = np.argmax(np.abs(feature_shap_values))
    most_influential_feature = FEATURES[most_influential_idx]

    return {
        "predicted_rul": predicted_rul,
        "explanation": explanation,
        "most_influential_feature": most_influential_feature,
        "shap_values": shap_values.tolist()  # Include raw values for debugging
    }


def explain_lstm_prediction_mean_abs(sequence: List[Dict[str, float]]) -> Dict[str, Any]:
    """
    Generate SHAP explanations using mean absolute SHAP values across time steps.

    This alternative aggregation method uses the mean of absolute SHAP values
    across time steps, which can be useful for understanding feature importance
    regardless of direction (positive/negative contribution).

    Args:
        sequence: List of dictionaries containing sensor readings for each time step.

    Returns:
        Dictionary containing explanation metrics.
    """
    # Validate input
    if len(sequence) != SEQUENCE_LENGTH:
        raise ValueError(
            f"Expected {SEQUENCE_LENGTH} sensor readings, got {len(sequence)}"
        )

    # Load model and scaler
    _load_model_and_scaler()

    # Convert sequence to DataFrame then to array for scaling
    df = pd.DataFrame(sequence)
    df = df[FEATURES]

    # Scale the data using the existing scaler
    scaled_data = _scaler.transform(df.values)

    # Reshape for LSTM input: (1, sequence_length, n_features)
    X = scaled_data.reshape(1, SEQUENCE_LENGTH, len(FEATURES))

    # Get model prediction
    prediction = _model.predict(X, verbose=0)
    predicted_rul = float(max(0, prediction[0][0]))

    # Get SHAP explainer
    explainer = _get_explainer()

    # Calculate SHAP values
    shap_values = explainer.shap_values(X)

    # shap_values can be a list or array depending on the explainer and model output
    if isinstance(shap_values, list):
        shap_values = np.array(shap_values[0])  # Take first element if it's a list
    else:
        shap_values = np.array(shap_values)

    # Remove singleton dimensions if present
    # Shape should be (1, sequence_length, n_features) after squeezing
    shap_values = np.squeeze(shap_values)

    # Ensure we have the expected shape
    if len(shap_values.shape) == 3 and shap_values.shape[0] == 1:
        # Remove batch dimension
        shap_values = shap_values[0]  # Shape: (sequence_length, n_features)
    elif len(shap_values.shape) == 2:
        # Already in correct shape (sequence_length, n_features)
        pass
    else:
        raise ValueError(f"Unexpected SHAP values shape: {shap_values.shape}")

    # Aggregate using mean absolute SHAP values across time steps
    # This gives us feature importance magnitude regardless of direction
    mean_abs_shap_values = np.mean(np.abs(shap_values), axis=0)  # Shape: (n_features,)

    # Create explanation dictionary
    explanation = {}
    for i, feature in enumerate(FEATURES):
        explanation[feature] = float(mean_abs_shap_values[i])

    # Determine most influential feature (highest mean absolute SHAP value)
    most_influential_idx = np.argmax(mean_abs_shap_values)
    most_influential_feature = FEATURES[most_influential_idx]

    return {
        "predicted_rul": predicted_rul,
        "explanation": explanation,
        "most_influential_feature": most_influential_feature,
        "method": "mean_absolute"
    }


if __name__ == "__main__":
    # Test the explainer with sample data
    print("Testing SHAP explainer...")

    # Create test sequence matching the format from existing code
    test_sequence = []
    for i in range(SEQUENCE_LENGTH):
        test_sequence.append({
            "temperature": 25.0 + (i * 0.1),  # Slightly increasing temperature
            "thickness": 8.0 - (i * 0.05),    # Decreasing thickness (wear)
            "braking_frequency": 0.1 + (i * 0.002),  # Slightly increasing braking
            "mileage": 10000 + (i * 50)       # Increasing mileage
        })

    try:
        result = explain_lstm_prediction(test_sequence)
        print("\nPrediction successful!")
        print(f"Predicted RUL: {result['predicted_rul']:.2f}")
        print("\nFeature contributions (SHAP values):")
        for feature, value in result['explanation'].items():
            print(f"  {feature}: {value:.4f}")
        print(f"\nMost influential feature: {result['most_influential_feature']}")

        # Also test the mean absolute version
        result_abs = explain_lstm_prediction_mean_abs(test_sequence)
        print("\n--- Mean Absolute SHAP Values ---")
        print(f"Predicted RUL: {result_abs['predicted_rul']:.2f}")
        print("Feature importance (mean |SHAP|):")
        for feature, value in result_abs['explanation'].items():
            print(f"  {feature}: {value:.4f}")
        print(f"Most influential feature: {result_abs['most_influential_feature']}")

    except Exception as e:
        print(f"Error during explanation: {e}")
        import traceback
        traceback.print_exc()