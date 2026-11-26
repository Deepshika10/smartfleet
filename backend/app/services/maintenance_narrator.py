"""Deterministic maintenance narrator. No LLM dependency.

Receives only already-computed values; never derives numbers or statuses.
"""


def build_reasoning(priority, action, evidence, stale, stale_reason,
                    confidence, flags, disclaimer):
    evidence_text = "; ".join(evidence) if evidence else "no supporting evidence recorded"
    text = (
        f"Priority {priority}: {action} "
        f"Evidence: {evidence_text}. "
        f"Confidence: {confidence}. {disclaimer}"
    )
    if stale:
        text += (
            f" Data-quality note: the underlying health assessment is stale "
            f"({stale_reason}); refresh it by re-running POST /health-assessment "
            f"before acting on this recommendation."
        )
    if "high_uncertainty" in (flags or []):
        text += " The predicted RUL interval is wide, so treat the estimate as advisory."
    return text
