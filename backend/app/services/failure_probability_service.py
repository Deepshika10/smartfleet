from ml.failure.failure_probability import (
    calculate_failure_probability
)


def predict_failure_probability(
    predicted_rul,
    uncertainty
):
    return calculate_failure_probability(
        predicted_rul=predicted_rul,
        uncertainty=uncertainty
    )