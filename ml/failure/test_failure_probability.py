import sys
import os

# Add project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ml.failure.failure_probability import calculate_failure_probability, FAILURE_HORIZON


def run_tests():
    print("=" * 60)
    print("  SmartFleet - Failure Probability Calculator Tests")
    print(f"  Failure Horizon: {FAILURE_HORIZON} days")
    print("=" * 60)

    test_cases = [
        {"name": "Imminent Failure (RUL < Horizon)", "rul": 15.0, "uncertainty": 5.0},
        {"name": "At Horizon (RUL == Horizon)", "rul": 30.0, "uncertainty": 5.0},
        {"name": "Safe RUL (RUL > Horizon)", "rul": 60.0, "uncertainty": 10.0},
        {"name": "High Uncertainty", "rul": 40.0, "uncertainty": 20.0},
        {"name": "Zero/Negative RUL", "rul": 0.0, "uncertainty": 2.0},
        {"name": "Zero Uncertainty Edge Case", "rul": 25.0, "uncertainty": 0.0},
    ]

    for i, test in enumerate(test_cases, 1):
        rul = test["rul"]
        unc = test["uncertainty"]
        res = calculate_failure_probability(rul, unc)

        print(f"\nTest {i}: {test['name']}")
        print(f"  Inputs      : Predicted RUL = {rul}, Uncertainty = {unc}")
        print(f"  Probability : {res['failure_probability_percent']}% ({res['failure_probability']})")
        print(f"  Risk Level  : {res['risk_level']}")

    print("\n" + "=" * 60)
    print("✓ All tests executed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    run_tests()
