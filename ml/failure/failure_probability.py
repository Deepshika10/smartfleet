import math


FAILURE_HORIZON = 30.0


def calculate_failure_probability(predicted_rul, uncertainty):
    """
    Estimate probability that the component will fail
    within the defined failure horizon.

    Parameters:
        predicted_rul: Mean predicted remaining useful life
        uncertainty: MC Dropout standard deviation

    Returns:
        failure_probability: value between 0 and 1
        risk_level: LOW / MEDIUM / HIGH / CRITICAL
    """

    predicted_rul = max(0.0, float(predicted_rul))
    uncertainty = max(0.0, float(uncertainty))

    # Avoid zero uncertainty causing division problems
    uncertainty = max(uncertainty, 0.1)

    # Calculate probability that actual RUL is
    # below the failure horizon.
    z_score = (FAILURE_HORIZON - predicted_rul) / uncertainty

    # Standard normal CDF
    probability = 0.5 * (1 + math.erf(z_score / math.sqrt(2)))

    # Keep probability within [0, 1]
    probability = max(0.0, min(1.0, probability))

    # Determine risk level
    if probability >= 0.90:
        risk_level = "CRITICAL"
    elif probability >= 0.70:
        risk_level = "HIGH"
    elif probability >= 0.40:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    return {
        "failure_probability": round(probability, 4),
        "failure_probability_percent": round(probability * 100, 2),
        "risk_level": risk_level
    }