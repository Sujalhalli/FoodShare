import csv
import os
import random


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "food_waste_dataset.csv")
ROW_COUNT = 2000
DATA_SOURCE = "Synthetic demonstration data; generated from assumptions; not measured"
RANDOM = random.Random(42)

ATTENDANCE_FACTORS = {"Low": 0.9, "Normal": 1.0, "High": 1.1}
MEAL_WASTE_FACTORS = {"Breakfast": 0.9, "Lunch": 1.0, "Dinner": 1.08}
EVENT_WASTE_FACTORS = {
    "Normal Day": 1.0,
    "Festival": 1.1,
    "Conference": 0.96,
    "Wedding": 1.14,
}
WEATHER_WASTE_FACTORS = {"Sunny": 0.98, "Cloudy": 1.0, "Rainy": 1.06}
WEEKEND_WASTE_FACTOR = 1.05
DAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
]
FIELDNAMES = [
    "previous_food_prepared_kg",
    "previous_people_served",
    "previous_food_waste_kg",
    "expected_people",
    "meal_type",
    "day_of_week",
    "event_type",
    "weather_condition",
    "expected_attendance",
    "actual_food_waste_kg",
    "data_source",
]


def make_row():
    previous_people = RANDOM.randint(10, 400)
    consumed_per_person = RANDOM.uniform(0.32, 0.58)
    previous_waste_fraction = RANDOM.uniform(0.02, 0.16)
    previous_food_prepared = (
        previous_people * consumed_per_person / (1 - previous_waste_fraction)
    )
    previous_food_waste = previous_food_prepared * previous_waste_fraction

    expected_people = RANDOM.randint(10, 400)
    meal_type = RANDOM.choice(list(MEAL_WASTE_FACTORS))
    day_of_week = RANDOM.choice(DAYS)
    event_type = RANDOM.choice(list(EVENT_WASTE_FACTORS))
    weather_condition = RANDOM.choice(list(WEATHER_WASTE_FACTORS))
    attendance = RANDOM.choice(list(ATTENDANCE_FACTORS))

    historical_consumption = previous_food_prepared - previous_food_waste
    consumption_per_person = max(
        0.30,
        min(historical_consumption / previous_people, 0.60),
    )
    expected_consumption = (
        expected_people * consumption_per_person * ATTENDANCE_FACTORS[attendance]
    )
    historical_waste_to_consumption = previous_food_waste / historical_consumption

    context_factor = (
        MEAL_WASTE_FACTORS[meal_type]
        * EVENT_WASTE_FACTORS[event_type]
        * WEATHER_WASTE_FACTORS[weather_condition]
        * (WEEKEND_WASTE_FACTOR if day_of_week in ("Saturday", "Sunday") else 1.0)
    )
    event_variation = max(0.55, RANDOM.gauss(1.0, 0.12))
    actual_food_waste = (
        expected_consumption
        * historical_waste_to_consumption
        * context_factor
        * event_variation
    )

    return {
        "previous_food_prepared_kg": round(previous_food_prepared, 3),
        "previous_people_served": previous_people,
        "previous_food_waste_kg": round(previous_food_waste, 3),
        "expected_people": expected_people,
        "meal_type": meal_type,
        "day_of_week": day_of_week,
        "event_type": event_type,
        "weather_condition": weather_condition,
        "expected_attendance": attendance,
        "actual_food_waste_kg": round(actual_food_waste, 3),
        "data_source": DATA_SOURCE,
    }


with open(DATA_PATH, "w", newline="", encoding="utf-8") as dataset_file:
    writer = csv.DictWriter(dataset_file, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerows(make_row() for _ in range(ROW_COUNT))

print(f"Wrote {ROW_COUNT} assumption-based demo rows to {DATA_PATH}")
print("These generated values are not real measurements or proof of model accuracy.")
