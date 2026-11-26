import requests
import random
import time

# ---------------------------------------
# Configuration
# ---------------------------------------

API_URL = "http://127.0.0.1:8000/sensor-readings"

VEHICLE_ID = 1
COMPONENT_ID = 1


# ---------------------------------------
# Initial sensor values
# ---------------------------------------

temperature = 70.0
thickness = 10.0
braking_frequency = 10
mileage = 24500.0


# ---------------------------------------
# Generate sensor data
# ---------------------------------------

def generate_sensor_data():

    global temperature
    global thickness
    global braking_frequency
    global mileage

    # Simulate braking frequency
    braking_frequency = random.randint(8, 25)

    # Temperature depends partly on braking frequency
    temperature = (
        60
        + braking_frequency * 1.2
        + random.uniform(-5, 5)
    )

    # Brake pad slowly wears down
    wear = random.uniform(0.005, 0.02)

    thickness -= wear

    # Mileage increases
    mileage += random.uniform(1, 5)

    # Prevent unrealistic values
    thickness = max(thickness, 2.0)

    return {
        "vehicle_id": VEHICLE_ID,
        "component_id": COMPONENT_ID,
        "temperature": round(temperature, 2),
        "thickness": round(thickness, 2),
        "braking_frequency": braking_frequency,
        "mileage": round(mileage, 2)
    }


# ---------------------------------------
# Send data to FastAPI
# ---------------------------------------

def send_sensor_data(data):

    try:

        response = requests.post(
            API_URL,
            json=data
        )

        if response.status_code == 200:

            print("✓ Sensor data sent successfully")

        else:

            print(
                "✗ Failed to send data:",
                response.status_code,
                response.text
            )

    except requests.exceptions.ConnectionError:

        print(
            "✗ Could not connect to SmartFleet API"
        )


# ---------------------------------------
# Main simulator loop
# ---------------------------------------

print("=" * 50)
print("SmartFleet Brake Pad Sensor Simulator")
print("=" * 50)

print()
print("Vehicle: CAR-001")
print("Component: BRAKE-001")
print()


while True:

    sensor_data = generate_sensor_data()

    print("-" * 50)

    print(
        f"Temperature       : "
        f"{sensor_data['temperature']} °C"
    )

    print(
        f"Pad Thickness     : "
        f"{sensor_data['thickness']} mm"
    )

    print(
        f"Braking Frequency : "
        f"{sensor_data['braking_frequency']}"
    )

    print(
        f"Mileage           : "
        f"{sensor_data['mileage']} km"
    )

    print()

    send_sensor_data(sensor_data)

    print()

    time.sleep(5)

