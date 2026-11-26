"""Deterministic template narrator. No LLM dependency."""


def build_summary(health_status, predicted_rul, failure_probability,
                  most_influential_feature, urgency,
                  shap_available=True):
    rul_text = f"{predicted_rul:.2f} days" if predicted_rul is not None else "unknown"
    if failure_probability is not None:
        prob_text = f"{round(float(failure_probability) * 100, 2)}%"
    else:
        prob_text = "unknown"
    if shap_available and most_influential_feature:
        factor_text = str(most_influential_feature)
    else:
        factor_text = "not determined (feature attribution unavailable)"
    return (
        f"Brake pad condition: {health_status}. "
        f"Predicted remaining useful life: {rul_text}. "
        f"Estimated probability of RUL falling within the 30-day horizon: {prob_text}. "
        f"Primary contributing factor: {factor_text}. "
        f"Recommended action: {urgency}"
    )
