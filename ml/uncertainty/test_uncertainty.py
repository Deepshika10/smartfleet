import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from ml.uncertainty.uncertainty_predictor import (
    predict_rul_with_uncertainty
)


result = predict_rul_with_uncertainty(

    temperature=82,

    thickness=8.2,

    braking_frequency=18,

    mileage=25000
)


print()
print(
    "RUL UNCERTAINTY RESULT"
)

print(
    "-----------------------"
)

print(
    f"Predicted RUL : "
    f"{result['predicted_rul']} days"
)

print(
    f"Uncertainty   : "
    f"±{result['uncertainty']} days"
)

print(
    f"Lower bound   : "
    f"{result['lower_bound']} days"
)

print(
    f"Upper bound   : "
    f"{result['upper_bound']} days"
)

print()
print(
    "Individual model predictions:"
)

for prediction in (
    result["individual_predictions"]
):

    print(
        f"  {prediction} days"
    )