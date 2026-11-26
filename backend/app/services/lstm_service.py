import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))


from ml.uncertainty.mc_dropout import (
    predict_with_uncertainty
)


SEQUENCE_LENGTH = 20


def prepare_sequence(
    sensor_readings
):

    if len(sensor_readings) < SEQUENCE_LENGTH:

        raise ValueError(
            f"At least {SEQUENCE_LENGTH} "
            "sensor readings are required."
        )

    # ---------------------------------------
    # Sort oldest → newest
    # ---------------------------------------

    sensor_readings = sorted(
        sensor_readings,
        key=lambda x: x.timestamp
    )

    # ---------------------------------------
    # Take latest 20
    # ---------------------------------------

    latest_readings = sensor_readings[
        -SEQUENCE_LENGTH:
    ]

    # ---------------------------------------
    # Convert database objects
    # to model input
    # ---------------------------------------

    sequence = []

    for reading in latest_readings:

        sequence.append({

            "temperature":
                reading.temperature,

            "thickness":
                reading.thickness,

            "braking_frequency":
                reading.braking_frequency,

            "mileage":
                reading.mileage
        })

    return sequence


def predict_from_sensor_readings(
    sensor_readings
):

    sequence = prepare_sequence(
        sensor_readings
    )

    result = (
        predict_with_uncertainty(
            sequence
        )
    )

    return result