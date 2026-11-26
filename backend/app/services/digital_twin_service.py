def calculate_health_score(
    thickness,
    temperature,
    braking_frequency
):
    """
    Calculate brake-pad health score from 0 to 100.
    """

    # -----------------------------
    # Thickness score
    # -----------------------------

    # New brake pad ≈ 10 mm
    # Critical thickness ≈ 3 mm

    thickness_score = (
        (thickness - 3) / (10 - 3)
    ) * 100

    thickness_score = max(
        0,
        min(100, thickness_score)
    )

    # -----------------------------
    # Temperature score
    # -----------------------------

    if temperature <= 70:

        temperature_score = 100

    elif temperature <= 100:

        temperature_score = (
            100 -
            ((temperature - 70) / 30) * 40
        )

    else:

        temperature_score = 40

    # -----------------------------
    # Braking frequency score
    # -----------------------------

    if braking_frequency <= 10:

        braking_score = 100

    elif braking_frequency <= 25:

        braking_score = (
            100 -
            ((braking_frequency - 10) / 15) * 30
        )

    else:

        braking_score = 60

    # -----------------------------
    # Final health score
    # -----------------------------

    health_score = (
        thickness_score * 0.6
        + temperature_score * 0.2
        + braking_score * 0.2
    )

    return round(health_score, 2)

def calculate_degradation_rate(
    previous_thickness,
    current_thickness,
    mileage_difference
):
    """
    Calculate brake-pad thickness degradation rate in mm/km.
    """

    if mileage_difference <= 0:
        return 0.0

    thickness_loss = (
        previous_thickness -
        current_thickness
    )

    if thickness_loss <= 0:
        return 0.0

    degradation_rate = (
        thickness_loss /
        mileage_difference
    )

    return round(
        max(0.0, degradation_rate),
        4
    )

def determine_status(health_score):

    if health_score >= 70:

        return "HEALTHY"

    elif health_score >= 40:

        return "WARNING"

    else:

        return "CRITICAL"