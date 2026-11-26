import numpy as np
import pandas as pd
import os


NUM_RUNS = 100

OUTPUT_FILE = (
    "ml/data/brake_pad_training_data.csv"
)


def generate_vehicle_run(run_id):

    rows = []

    thickness = np.random.uniform(
        9.5,
        10.0
    )

    mileage = np.random.uniform(
        20000,
        50000
    )

    time_step = 0

    while thickness > 3.0:

        braking_frequency = np.random.randint(
            8,
            30
        )

        temperature = (
            60
            + braking_frequency * 1.4
            + np.random.normal(0, 4)
        )

        wear_rate = (
            0.01
            + braking_frequency * 0.0005
            + max(0, temperature - 80)
            * 0.0002
        )

        wear = max(
            0.002,
            np.random.normal(
                wear_rate,
                0.002
            )
        )

        thickness -= wear

        mileage += np.random.uniform(
            20,
            80
        )

        remaining_thickness = (
            thickness - 3.0
        )

        estimated_daily_wear = (
            wear_rate * 10
        )

        if estimated_daily_wear > 0:

            rul = (
                remaining_thickness
                / estimated_daily_wear
            )

        else:

            rul = 0

        rul = max(
            0,
            rul
        )

        rows.append({

            "run_id":
                run_id,

            "time_step":
                time_step,

            "temperature":
                round(
                    temperature,
                    2
                ),

            "thickness":
                round(
                    thickness,
                    4
                ),

            "braking_frequency":
                braking_frequency,

            "mileage":
                round(
                    mileage,
                    2
                ),

            "rul":
                round(
                    rul,
                    2
                )
        })

        time_step += 1

    return rows


def main():

    all_data = []

    print(
        f"Generating {NUM_RUNS} degradation runs..."
    )

    for run_id in range(
        1,
        NUM_RUNS + 1
    ):

        run_data = generate_vehicle_run(
            run_id
        )

        all_data.extend(
            run_data
        )

    df = pd.DataFrame(
        all_data
    )

    os.makedirs(
        "ml/data",
        exist_ok=True
    )

    df.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print()
    print(
        "Dataset generated successfully!"
    )

    print(
        f"Total rows: {len(df)}"
    )

    print(
        f"Total runs: {df['run_id'].nunique()}"
    )

    print()
    print(df.head())


if __name__ == "__main__":
    main()