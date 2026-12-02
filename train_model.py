import os

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "food_waste_dataset.csv")
MODEL_PATH = os.path.join(BASE_DIR, "food_waste_model.pkl")

NUMERIC_FEATURES = [
    "previous_food_prepared_kg",
    "previous_people_served",
    "previous_food_waste_kg",
    "expected_people",
]
CATEGORICAL_FEATURES = [
    "meal_type",
    "day_of_week",
    "event_type",
    "weather_condition",
    "expected_attendance",
]
TARGET = "actual_food_waste_kg"

data = pd.read_csv(DATA_PATH)
required_columns = NUMERIC_FEATURES + CATEGORICAL_FEATURES + [TARGET]
missing_columns = sorted(set(required_columns) - set(data.columns))
if missing_columns:
    raise ValueError(f"Dataset is missing required columns: {', '.join(missing_columns)}")
if data[required_columns].isnull().any().any():
    raise ValueError("Dataset contains missing feature or target values.")
if (data["previous_food_prepared_kg"] <= 0).any():
    raise ValueError("Previous food prepared must be greater than zero.")
if (data["previous_people_served"] <= 0).any():
    raise ValueError("Previous people served must be greater than zero.")
if (data["previous_food_waste_kg"] < 0).any():
    raise ValueError("Previous food waste cannot be negative.")
if (data["previous_food_waste_kg"] > data["previous_food_prepared_kg"]).any():
    raise ValueError("Previous food waste cannot exceed food prepared.")
if (data[TARGET] < 0).any():
    raise ValueError("Actual food waste cannot be negative.")

features = data[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
target = data[TARGET]
X_train, X_test, y_train, y_test = train_test_split(
    features,
    target,
    test_size=0.2,
    random_state=42,
)

preprocessor = ColumnTransformer(
    transformers=[
        ("numeric", "passthrough", NUMERIC_FEATURES),
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
    ]
)
model = Pipeline(
    steps=[
        ("preprocessor", preprocessor),
        (
            "regressor",
            RandomForestRegressor(
                n_estimators=300,
                min_samples_leaf=3,
                random_state=42,
                n_jobs=-1,
            ),
        ),
    ]
)

model.fit(X_train, y_train)
test_predictions = model.predict(X_test)
print(f"Rows: {len(data)} ({len(X_train)} train, {len(X_test)} test)")
print(f"Holdout MAE: {mean_absolute_error(y_test, test_predictions):.2f} kg")
print(f"Holdout RMSE: {mean_squared_error(y_test, test_predictions) ** 0.5:.2f} kg")
print(f"Holdout R²: {r2_score(y_test, test_predictions):.3f}")
print("Metrics above measure performance on the generated demo data, not real kitchens.")

model.fit(features, target)
joblib.dump(model, MODEL_PATH)
print(f"Saved model to {MODEL_PATH}")
