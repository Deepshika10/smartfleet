"""
Test suite for SHAP explainer functionality.

This test verifies that the SHAP explainer correctly:
1. Loads the actual saved LSTM model
2. Loads the actual saved scaler
3. Processes valid sensor sequences
4. Generates SHAP explanations
5. Returns expected feature names and finite values
"""

import os
import sys
import unittest
import numpy as np
import pandas as pd

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from ml.explainability.shap_explainer import (
    explain_lstm_prediction,
    explain_lstm_prediction_mean_abs,
    FEATURES,
    SEQUENCE_LENGTH
)


class TestSHAPExplainer(unittest.TestCase):
    """Test cases for SHAP explainer functionality."""

    def setUp(self):
        """Set up test data before each test."""
        # Create a valid sequence of 20 sensor readings
        self.valid_sequence = []
        for i in range(SEQUENCE_LENGTH):
            self.valid_sequence.append({
                "temperature": 25.0 + (i * 0.1),      # 25.0 to 26.9
                "thickness": 8.0 - (i * 0.05),        # 8.0 to 7.05 (wear)
                "braking_frequency": 0.1 + (i * 0.002), # 0.1 to 0.138
                "mileage": 10000 + (i * 50)           # 10000 to 10950
            })

    def test_load_model_and_scaler(self):
        """Test that the model and scaler load correctly."""
        # This test runs implicitly when we call the explanation functions
        # If loading fails, an exception will be raised
        try:
            result = explain_lstm_prediction(self.valid_sequence)
            self.assertIsInstance(result, dict)
            self.assertIn('predicted_rul', result)
            self.assertIn('explanation', result)
        except Exception as e:
            self.fail(f"Failed to load model or scaler: {e}")

    def test_explain_lstm_prediction_returns_correct_structure(self):
        """Test that explanation returns expected structure."""
        result = explain_lstm_prediction(self.valid_sequence)

        # Check that all expected keys are present
        self.assertIn('predicted_rul', result)
        self.assertIn('explanation', result)
        self.assertIn('most_influential_feature', result)

        # Check that predicted_rul is a number
        self.assertIsInstance(result['predicted_rul'], (int, float))
        self.assertGreaterEqual(result['predicted_rul'], 0)

        # Check that explanation is a dict with correct features
        self.assertIsInstance(result['explanation'], dict)
        self.assertEqual(set(result['explanation'].keys()), set(FEATURES))

        # Check that most_influential_feature is one of the expected features
        self.assertIn(result['most_influential_feature'], FEATURES)

        # Check that all SHAP values are finite numbers
        for feature, value in result['explanation'].items():
            self.assertIsInstance(value, (int, float))
            self.assertFalse(np.isnan(value), f"SHAP value for {feature} is NaN")
            self.assertFalse(np.isinf(value), f"SHAP value for {feature} is Inf")

    def test_explain_lstm_prediction_mean_abs(self):
        """Test the mean absolute SHAP values version."""
        result = explain_lstm_prediction_mean_abs(self.valid_sequence)

        # Check structure
        self.assertIn('predicted_rul', result)
        self.assertIn('explanation', result)
        self.assertIn('most_influential_feature', result)
        self.assertIn('method', result)
        self.assertEqual(result['method'], 'mean_absolute')

        # Check values
        self.assertIsInstance(result['predicted_rul'], (int, float))
        self.assertGreaterEqual(result['predicted_rul'], 0)

        self.assertIsInstance(result['explanation'], dict)
        self.assertEqual(set(result['explanation'].keys()), set(FEATURES))

        self.assertIn(result['most_influential_feature'], FEATURES)

        # Check that all values are finite and non-negative (since we use absolute values)
        for feature, value in result['explanation'].items():
            self.assertIsInstance(value, (int, float))
            self.assertGreaterEqual(value, 0, f"Mean absolute SHAP value for {feature} should be non-negative")
            self.assertFalse(np.isnan(value), f"Mean absolute SHAP value for {feature} is NaN")
            self.assertFalse(np.isinf(value), f"Mean absolute SHAP value for {feature} is Inf")

    def test_different_sequences_give_different_explanations(self):
        """Test that different input sequences produce different explanations."""
        # Create a second sequence with different patterns
        sequence2 = []
        for i in range(SEQUENCE_LENGTH):
            sequence2.append({
                "temperature": 30.0 - (i * 0.1),      # Decreasing temperature
                "thickness": 7.0 + (i * 0.02),        # Increasing thickness (unusual)
                "braking_frequency": 0.2 - (i * 0.005), # Decreasing braking
                "mileage": 15000 - (i * 25)           # Decreasing mileage (unusual)
            })

        result1 = explain_lstm_prediction(self.valid_sequence)
        result2 = explain_lstm_prediction(sequence2)

        # The explanations should be different (not identical)
        explanations_same = True
        for feature in FEATURES:
            if abs(result1['explanation'][feature] - result2['explanation'][feature]) > 1e-6:
                explanations_same = False
                break

        # They should not be exactly the same
        self.assertFalse(explanations_same, "Different sequences should produce different explanations")

    def test_invalid_sequence_length_raises_error(self):
        """Test that incorrect sequence length raises appropriate error."""
        # Too short
        short_sequence = self.valid_sequence[:-1]  # Remove one element
        with self.assertRaises(ValueError):
            explain_lstm_prediction(short_sequence)

        # Too long
        long_sequence = self.valid_sequence + [self.valid_sequence[0]]  # Add one element
        with self.assertRaises(ValueError):
            explain_lstm_prediction(long_sequence)

    def test_explanation_associated_with_prediction(self):
        """Test that the explanation corresponds to the actual prediction."""
        result = explain_lstm_prediction(self.valid_sequence)

        # The predicted_rul should be a reasonable value
        # Based on the model training, RUL values should be in a reasonable range
        self.assertGreaterEqual(result['predicted_rul'], 0)
        self.assertLess(result['predicted_rul'], 100)  # Assuming reasonable upper bound

        # Most influential feature should make sense
        # Thickness is likely to be influential as it directly relates to wear
        self.assertIn(result['most_influential_feature'], ['thickness', 'temperature', 'braking_frequency', 'mileage'])


if __name__ == '__main__':
    unittest.main()