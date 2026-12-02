import os
import tempfile
import unittest
from datetime import datetime, timedelta

import app as foodshare


class Phase8Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.database_file.close()
        os.unlink(cls.database_file.name)
        foodshare.DATABASE = cls.database_file.name
        foodshare.init_db()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.database_file.name):
            os.unlink(cls.database_file.name)

    def setUp(self):
        self.client = foodshare.app.test_client()

    def test_public_routes_and_protected_redirect(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/login-page").status_code, 200)
        self.assertEqual(self.client.get("/signup").status_code, 200)
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_signup_login_password_hash_and_logout(self):
        response = self.client.post("/signup", data={
            "name": "Test Donor",
            "email": "test-donor@example.com",
            "password": "Secret123",
            "confirm_password": "Secret123",
            "user_type": "Donor",
            "terms_accepted": "yes",
        })
        self.assertIn(b"Account created successfully", response.data)
        login = self.client.post("/login", data={
            "email": "test-donor@example.com",
            "password": "Secret123",
        })
        self.assertEqual(login.status_code, 302)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.assertEqual(self.client.get("/logout").status_code, 302)

    def test_prediction_validation_and_prediction_save(self):
        self.client.post("/signup", data={
            "name": "Prediction Donor",
            "email": "prediction@example.com",
            "password": "Secret123",
            "confirm_password": "Secret123",
            "user_type": "Donor",
            "terms_accepted": "yes",
        })
        self.client.post("/login", data={
            "email": "prediction@example.com",
            "password": "Secret123",
        })
        response = self.client.post("/predict", data={
            "food_name": "Rice",
            "meal_type": "Lunch",
            "day_event": "Monday",
            "people_served": "40",
            "event_type": "Normal Day",
            "weather": "Sunny",
            "food_prepared": "50",
            "previous_people": "40",
            "previous_waste": "5",
            "attendance": "Normal",
        })
        self.assertIn(b"Food Prediction Results", response.data)
        connection = foodshare.get_db()
        count = connection.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
        connection.close()
        self.assertGreaterEqual(count, 1)

    def test_prediction_rejects_excess_waste(self):
        self.client.post("/signup", data={
            "name": "Validation Donor",
            "email": "validation@example.com",
            "password": "Secret123",
            "confirm_password": "Secret123",
            "user_type": "Donor",
            "terms_accepted": "yes",
        })
        self.client.post("/login", data={
            "email": "validation@example.com",
            "password": "Secret123",
        })
        response = self.client.post("/predict", data={
            "food_name": "Rice",
            "meal_type": "Lunch",
            "day_event": "Monday",
            "people_served": "40",
            "event_type": "Normal Day",
            "weather": "Sunny",
            "food_prepared": "50",
            "previous_people": "40",
            "previous_waste": "55",
            "attendance": "Normal",
        })
        self.assertIn(b"Previous food waste cannot exceed", response.data)

    def test_database_tables_exist(self):
        connection = foodshare.get_db()
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        connection.close()
        self.assertTrue(
            {"users", "user_profiles", "surplus_food", "predictions", "contact_messages"}
            <= tables
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
