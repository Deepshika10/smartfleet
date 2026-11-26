import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from ml.uncertainty.mc_dropout import (
    predict_with_uncertainty
)


def create_sequence(
    thickness_start,
    temperature_start
):

    sequence = []

    for i in range(20):

        sequence.append({

            "temperature":
                temperature_start
                + i * 0.3,

            "thickness":
                thickness_start
                - i * 0.025,

            "braking_frequency":
                15 + (i % 4),

            "mileage":
                25000 + i * 50
        })

    return sequence


# =======================================
# TEST 1 — Healthy brake pad
# =======================================

healthy_sequence = create_sequence(
    thickness_start=9.5,
    temperature_start=65
)

healthy_result = (
    predict_with_uncertainty(
        healthy_sequence
    )
)


# =======================================
# TEST 2 — Moderately worn brake pad
# =======================================

moderate_sequence = create_sequence(
    thickness_start=6.5,
    temperature_start=80
)

moderate_result = (
    predict_with_uncertainty(
        moderate_sequence
    )
)


# =======================================
# TEST 3 — Highly worn brake pad
# =======================================

critical_sequence = create_sequence(
    thickness_start=4.0,
    temperature_start=95
)

critical_result = (
    predict_with_uncertainty(
        critical_sequence
    )
)


# =======================================
# Print results
# =======================================

print()
print("=" * 60)
print("MONTE CARLO DROPOUT TEST")
print("=" * 60)


print()
print("HEALTHY BRAKE PAD")
print("------------------")

print(
    f"RUL         : "
    f"{healthy_result['predicted_rul']} days"
)

print(
    f"Uncertainty : "
    f"±{healthy_result['uncertainty']} days"
)

print(
    f"Range       : "
    f"{healthy_result['lower_bound']} - "
    f"{healthy_result['upper_bound']} days"
)


print()
print("MODERATELY WORN BRAKE PAD")
print("--------------------------")

print(
    f"RUL         : "
    f"{moderate_result['predicted_rul']} days"
)

print(
    f"Uncertainty : "
    f"±{moderate_result['uncertainty']} days"
)

print(
    f"Range       : "
    f"{moderate_result['lower_bound']} - "
    f"{moderate_result['upper_bound']} days"
)


print()
print("CRITICALLY WORN BRAKE PAD")
print("--------------------------")

print(
    f"RUL         : "
    f"{critical_result['predicted_rul']} days"
)

print(
    f"Uncertainty : "
    f"±{critical_result['uncertainty']} days"
)

print(
    f"Range       : "
    f"{critical_result['lower_bound']} - "
    f"{critical_result['upper_bound']} days"
)


print()
print("=" * 60)