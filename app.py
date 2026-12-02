from flask import Flask, render_template, request, session, redirect, url_for, jsonify
import sqlite3
import joblib
import math
import os
import uuid
import sklearn
import pandas as pd
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import re

app = Flask(__name__)
app.secret_key = os.environ.get("FOODSHARE_SECRET_KEY") or os.urandom(32)

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.environ.get("FOODSHARE_DATABASE", os.path.join(PROJECT_ROOT, "food_waste.db"))

model = joblib.load(os.environ.get("FOODSHARE_MODEL", os.path.join(PROJECT_ROOT, "food_waste_model.pkl")))


def get_db():
    database_directory = os.path.dirname(DATABASE)
    if database_directory:
        os.makedirs(database_directory, exist_ok=True)
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def valid_email(email):
    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
    return re.match(pattern, email) is not None


def valid_name(name):
    pattern = r"^[A-Za-z][A-Za-z .'-]{1,49}$"
    return re.match(pattern, name) is not None


def recipient_profile_missing_fields(user, profile):
    if user["user_type"] != "Recipient":
        return []

    required_fields = (
        ("phone", "Phone number"),
        ("organization_name", "Organization name"),
        ("contact_person", "Contact person"),
        ("address", "Full address"),
        ("city", "City"),
        ("state", "State"),
        ("pincode", "PIN code"),
    )
    missing_fields = [
        label for field, label in required_fields
        if not (profile.get(field) or "").strip()
    ]
    if (profile.get("organization_type") or "").strip() not in ("NGO", "Orphanage"):
        missing_fields.insert(1, "Organization type (NGO or Orphanage)")
    if not (user["name"] or "").strip():
        missing_fields.insert(0, "Full name")
    return missing_fields


def init_db():
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            user_type TEXT NOT NULL,
            terms_accepted_at TEXT,
            registration_date TEXT
        )
    """)

    user_columns = {
        column["name"]
        for column in conn.execute("PRAGMA table_info(users)").fetchall()
    }
    if "terms_accepted_at" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN terms_accepted_at TEXT")
    if "registration_date" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN registration_date TEXT")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            phone TEXT,
            profile_photo_path TEXT,
            organization_name TEXT,
            organization_type TEXT,
            contact_person TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            pincode TEXT,
            food_preference TEXT,
            donation_preference TEXT,
            pickup_available INTEGER NOT NULL DEFAULT 0,
            delivery_available INTEGER NOT NULL DEFAULT 0,
            preferred_pickup_time TEXT,
            notify_requests INTEGER NOT NULL DEFAULT 1,
            notify_pickup INTEGER NOT NULL DEFAULT 1,
            notify_prediction INTEGER NOT NULL DEFAULT 0
        )
    """)

    profile_columns = {
        column["name"]
        for column in conn.execute("PRAGMA table_info(user_profiles)").fetchall()
    }
    if "login_phone" in profile_columns:
        conn.execute("DROP INDEX IF EXISTS idx_user_profiles_login_phone")
        conn.execute("UPDATE user_profiles SET login_phone = NULL")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS surplus_food (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            preparation_time TEXT NOT NULL,
            availability TEXT NOT NULL
        )
    """)

    columns = conn.execute(
        "PRAGMA table_info(surplus_food)"
    ).fetchall()

    column_names = [column["name"] for column in columns]

    if "status" not in column_names:
        conn.execute(
            "ALTER TABLE surplus_food ADD COLUMN status TEXT DEFAULT 'Available'"
        )

    if "created_at" not in column_names:
        conn.execute(
            "ALTER TABLE surplus_food ADD COLUMN created_at TEXT"
        )

    if "user_email" not in column_names:
        conn.execute(
            "ALTER TABLE surplus_food ADD COLUMN user_email TEXT"
        )

    surplus_columns = {
        "food_category": "TEXT",
        "food_type": "TEXT",
        "quantity_unit": "TEXT",
        "people_fed": "INTEGER",
        "description": "TEXT",
        "photo_path": "TEXT",
        "preparation_date": "TEXT",
        "safe_deadline": "TEXT",
        "storage_condition": "TEXT",
        "packaging_status": "TEXT",
        "food_condition": "TEXT",
        "donor_name": "TEXT",
        "donor_type": "TEXT",
        "contact_number": "TEXT",
        "pickup_address": "TEXT",
        "pickup_time": "TEXT",
        "delivery_option": "TEXT",
        "recipient_type": "TEXT",
        "donation_availability": "TEXT",
        "recipient_email": "TEXT",
        "pickup_responsibility": "TEXT",
        "special_instructions": "TEXT",
        "handling_confirmed": "INTEGER DEFAULT 0",
    }

    for column_name, column_type in surplus_columns.items():
        if column_name not in column_names:
            conn.execute(
                f"ALTER TABLE surplus_food ADD COLUMN {column_name} {column_type}"
            )

    conn.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_prepared REAL NOT NULL,
            people_served INTEGER NOT NULL,
            previous_waste REAL NOT NULL,
            predicted_waste REAL NOT NULL,
            waste_status TEXT NOT NULL,
            created_at TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS contact_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    columns = conn.execute(
        "PRAGMA table_info(predictions)"
    ).fetchall()

    column_names = [column["name"] for column in columns]

    if "user_email" not in column_names:
        conn.execute(
            "ALTER TABLE predictions ADD COLUMN user_email TEXT"
        )

    if "feedback" not in column_names:
        conn.execute(
            "ALTER TABLE predictions ADD COLUMN feedback TEXT DEFAULT 'Not Reviewed'"
        )

    prediction_columns = {
        "user_id": "INTEGER",
        "food_name": "TEXT",
        "meal_type": "TEXT",
        "day_of_week": "TEXT",
        "event_type": "TEXT",
        "weather_condition": "TEXT",
        "expected_attendance": "TEXT",
        "previous_people_served": "INTEGER",
        "recommended_food": "REAL",
        "expected_consumption": "REAL",
        "model_name": "TEXT",
        "model_version": "TEXT",
        "actual_food_prepared": "REAL",
        "actual_people_served": "INTEGER",
        "actual_food_waste": "REAL",
        "actual_recorded_at": "TEXT",
    }

    for column_name, column_type in prediction_columns.items():
        if column_name not in column_names:
            conn.execute(
                f"ALTER TABLE predictions ADD COLUMN {column_name} {column_type}"
            )

    conn.execute(
        """
        UPDATE surplus_food
        SET status = CASE
            WHEN status IN (
                'Awaiting Recipient Response', 'Reassigned - Awaiting Response',
                'Reassignment Required', 'Expired'
            ) THEN 'Available'
            WHEN status IN (
                'Accepted - Collection Pending', 'Awaiting Donor Confirmation',
                'Accepted', 'Picked Up'
            ) THEN 'Requested'
            WHEN status = 'Completed' THEN 'Donated'
            ELSE status
        END
        WHERE status IN (
            'Awaiting Recipient Response', 'Reassigned - Awaiting Response',
            'Reassignment Required', 'Expired', 'Accepted - Collection Pending',
            'Awaiting Donor Confirmation', 'Accepted', 'Picked Up', 'Completed'
        )
        """
    )

    conn.commit()
    conn.close()


init_db()

@app.route("/")
def home():
    if "email" in session:
        return redirect("/dashboard")

    return render_template("index.html", active_tab="login")


@app.route("/login-page")
@app.route("/login", methods=["GET", "POST"])
def login():
    if "email" in session:
        return redirect("/dashboard")

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            return render_template(
                "login.html",
                message="Please enter your email and password.",
                message_type="error",
                active_tab="login"
            )

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = ?",
            (email,)
        ).fetchone()
        conn.close()

        if not user:
            return render_template(
                "login.html",
                message="Account not found. Check your email or sign up.",
                message_type="error",
                active_tab="login"
            )

        if not check_password_hash(user["password"], password):
            return render_template(
                "login.html",
                message="Incorrect password.",
                message_type="error",
                active_tab="login"
            )

        session["name"] = user["name"]
        session["email"] = user["email"]
        session["user_type"] = user["user_type"]
        session.permanent = request.form.get("remember") == "on"

        return redirect("/dashboard")

    return render_template("login.html", active_tab="login")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "email" in session:
        return redirect("/dashboard")

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        user_type = request.form.get("user_type", "")

        terms_accepted = request.form.get("terms_accepted") == "yes"
        if not name or not email or not password or not confirm_password or not user_type:
            return render_template(
                "signup.html",
                message="Please fill all details.",
                message_type="error",
                active_tab="signup"
            )

        if not terms_accepted:
            return render_template(
                "signup.html",
                message="Please acknowledge that this prototype stores submitted account and form details.",
                message_type="error",
                active_tab="signup"
            )

        if not valid_name(name):
            return render_template(
                "signup.html",
                message="Please enter a valid name.",
                message_type="error",
                active_tab="signup"
            )

        if not valid_email(email):
            return render_template(
                "signup.html",
                message="Please enter a valid email address.",
                message_type="error",
                active_tab="signup"
            )

        if len(password) < 6:
            return render_template(
                "signup.html",
                message="Password must be at least 6 characters.",
                message_type="error",
                active_tab="signup"
            )

        if password != password.strip():
            return render_template(
                "signup.html",
                message="Password must not begin or end with spaces.",
                message_type="error",
                active_tab="signup"
            )

        if password != confirm_password:
            return render_template(
                "signup.html",
                message="Passwords do not match.",
                message_type="error",
                active_tab="signup"
            )

        if user_type not in ["Donor", "Recipient"]:
            return render_template(
                "signup.html",
                message="Please select a valid user type.",
                message_type="error",
                active_tab="signup"
            )

        conn = get_db()
        conn.execute("BEGIN IMMEDIATE")

        existing_user = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if existing_user:
            conn.close()
            return render_template(
                "signup.html",
                message="Email already registered. Please login.",
                message_type="error",
                active_tab="signup"
            )

        hashed_password = generate_password_hash(password)

        conn.execute(
            """
            INSERT INTO users
                (name, email, password, user_type, terms_accepted_at, registration_date)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                email,
                hashed_password,
                user_type,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        )

        conn.commit()
        conn.close()

        return render_template(
            "login.html",
            message="Account created successfully. Please login.",
            message_type="success",
            active_tab="login"
        )

    return render_template("signup.html", active_tab="signup")


@app.route("/dashboard")
def dashboard():
    if "email" not in session:
        return redirect("/")

    conn = get_db()

    email = session["email"]
    user_type = session.get("user_type", "Donor")
    name = session.get("name", "User")

    total_food = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM surplus_food
        WHERE user_email = ?
        """,
        (email,)
    ).fetchone()["count"]

    total_quantity = conn.execute(
        """
        SELECT COALESCE(SUM(quantity), 0) AS total
        FROM surplus_food
        WHERE user_email = ?
          AND COALESCE(quantity_unit, 'kg') = 'kg'
        """,
        (email,)
    ).fetchone()["total"]

    available_food = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM surplus_food
        WHERE user_email = ?
        AND status = 'Available'
        """,
        (email,)
    ).fetchone()["count"]

    donated_food = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM surplus_food
        WHERE user_email = ?
        AND status = 'Donated'
        """,
        (email,)
    ).fetchone()["count"]

    donated_quantity = conn.execute(
        """
        SELECT COALESCE(SUM(quantity), 0) AS total
        FROM surplus_food
        WHERE user_email = ?
          AND status IN ('Donated', 'Completed')
          AND COALESCE(quantity_unit, 'kg') = 'kg'
        """,
        (email,)
    ).fetchone()["total"]

    total_predictions = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM predictions
        WHERE user_email = ?
        """,
        (email,)
    ).fetchone()["count"]

    low_predictions = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM predictions
        WHERE user_email = ?
        AND waste_status = 'Low'
        """,
        (email,)
    ).fetchone()["count"]

    medium_predictions = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM predictions
        WHERE user_email = ?
        AND waste_status = 'Medium'
        """,
        (email,)
    ).fetchone()["count"]

    high_predictions = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM predictions
        WHERE user_email = ?
        AND waste_status = 'High'
        """,
        (email,)
    ).fetchone()["count"]

    useful_predictions = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM predictions
        WHERE user_email = ?
        AND feedback = 'Useful'
        """,
        (email,)
    ).fetchone()["count"]

    not_useful_predictions = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM predictions
        WHERE user_email = ?
        AND feedback = 'Not Useful'
        """,
        (email,)
    ).fetchone()["count"]

    reviewed_predictions = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM predictions
        WHERE user_email = ?
        AND feedback IN ('Useful', 'Not Useful')
        """,
        (email,)
    ).fetchone()["count"]

    # Total predicted waste sum
    predicted_waste_row = conn.execute(
        """
        SELECT COALESCE(SUM(predicted_waste), 0) AS total
        FROM predictions
        WHERE user_email = ?
        """,
        (email,)
    ).fetchone()
    predicted_waste_total = round(predicted_waste_row["total"], 1) if predicted_waste_row else 0

    # People helped calculation (~2.5 meals per kg donated)
    people_helped = int(donated_quantity * 2.5) if donated_quantity > 0 else 0

    # Recent donations are limited to the signed-in donor's records.
    recent_donations = conn.execute(
        """
        SELECT surplus_food.*,
               recipient.name AS recipient_account_name
        FROM surplus_food
        LEFT JOIN users AS recipient
          ON recipient.email = surplus_food.recipient_email
        WHERE surplus_food.user_email = ?
        ORDER BY surplus_food.id DESC
        LIMIT 5
        """,
        (email,)
    ).fetchall()

    if user_type == "Recipient":
        recipient = conn.execute(
            """
            SELECT user_profiles.organization_type
            FROM users
            LEFT JOIN user_profiles ON user_profiles.user_id = users.id
            WHERE users.email = ? AND users.user_type = 'Recipient'
            """,
            (email,)
        ).fetchone()
        if recipient:
            organization_type = recipient["organization_type"] or ""
            total_food = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM surplus_food
                WHERE recipient_email = ?
                   OR (
                       COALESCE(status, 'Available') = 'Available'
                       AND COALESCE(donation_availability, 'Public') != 'Specific organization'
                       AND (
                           COALESCE(recipient_type, 'Any organization') = 'Any organization'
                           OR recipient_type = ?
                       )
                   )
                """,
                (email, organization_type)
            ).fetchone()["count"]
            total_quantity = conn.execute(
                """
                SELECT COALESCE(SUM(quantity), 0) AS total
                FROM surplus_food
                WHERE COALESCE(quantity_unit, 'kg') = 'kg'
                  AND (
                      recipient_email = ?
                      OR (
                          COALESCE(status, 'Available') = 'Available'
                          AND COALESCE(donation_availability, 'Public') != 'Specific organization'
                          AND (
                              COALESCE(recipient_type, 'Any organization') = 'Any organization'
                              OR recipient_type = ?
                          )
                      )
                  )
                """,
                (email, organization_type)
            ).fetchone()["total"]
            available_food = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM surplus_food
                WHERE COALESCE(status, 'Available') = 'Available'
                  AND (
                      recipient_email = ?
                      OR (
                          COALESCE(donation_availability, 'Public') != 'Specific organization'
                          AND (
                              COALESCE(recipient_type, 'Any organization') = 'Any organization'
                              OR recipient_type = ?
                          )
                      )
                  )
                """,
                (email, organization_type)
            ).fetchone()["count"]
            donated_food = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM surplus_food
                WHERE recipient_email = ? AND status IN ('Donated', 'Completed')
                """,
                (email,)
            ).fetchone()["count"]
            donated_quantity = conn.execute(
                """
                SELECT COALESCE(SUM(quantity), 0) AS total
                FROM surplus_food
                WHERE recipient_email = ?
                  AND status IN ('Donated', 'Completed')
                  AND COALESCE(quantity_unit, 'kg') = 'kg'
                """,
                (email,)
            ).fetchone()["total"]
            recent_donations = conn.execute(
                """
                SELECT surplus_food.*, donor.name AS donor_account_name,
                       surplus_food.status AS offer_status
                FROM surplus_food
                LEFT JOIN users AS donor ON donor.email = surplus_food.user_email
                WHERE surplus_food.recipient_email = ?
                   OR (
                       COALESCE(surplus_food.status, 'Available') = 'Available'
                       AND COALESCE(surplus_food.donation_availability, 'Public') != 'Specific organization'
                       AND (
                           COALESCE(surplus_food.recipient_type, 'Any organization') = 'Any organization'
                           OR surplus_food.recipient_type = ?
                       )
                   )
                ORDER BY id DESC
                LIMIT 5
                """,
                (email, organization_type)
            ).fetchall()

    conn.close()

    if reviewed_predictions > 0:
        useful_percentage = round(
            (useful_predictions / reviewed_predictions) * 100, 2
        )
    else:
        useful_percentage = 0

    current_date = datetime.now().strftime("%a, %b %d, %Y")

    return render_template(
        "dashboard.html",
        name=name,
        email=email,
        user_type=user_type,
        current_date=current_date,
        total_food=total_food,
        total_quantity=round(total_quantity, 1),
        available_food=available_food,
        donated_food=donated_food,
        donated_quantity=round(donated_quantity, 1),
        total_predictions=total_predictions,
        predicted_waste_total=predicted_waste_total,
        people_helped=people_helped,
        recent_donations=recent_donations,
        low_predictions=low_predictions,
        medium_predictions=medium_predictions,
        high_predictions=high_predictions,
        useful_predictions=useful_predictions,
        not_useful_predictions=not_useful_predictions,
        reviewed_predictions=reviewed_predictions,
        useful_percentage=useful_percentage
    )


@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "email" not in session:
        return redirect("/")

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (session["email"],)
    ).fetchone()
    if not user:
        conn.close()
        session.clear()
        return redirect("/")

    profile_row = conn.execute(
        "SELECT * FROM user_profiles WHERE user_id = ?",
        (user["id"],)
    ).fetchone()
    profile_data = dict(profile_row) if profile_row else {}

    def render_profile(error=None, status=200):
        profile_missing_fields = recipient_profile_missing_fields(user, profile_data)
        prediction_stats = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(recommended_food), 0) AS recommended
            FROM predictions WHERE user_email = ?
            """,
            (user["email"],)
        ).fetchone()
        if user["user_type"] == "Recipient":
            donation_stats = conn.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN status IN ('Donated', 'Completed') THEN 1 ELSE 0 END) AS completed,
                       COALESCE(SUM(CASE
                           WHEN status IN ('Donated', 'Completed')
                            AND LOWER(COALESCE(quantity_unit, '')) = 'kg'
                           THEN quantity ELSE 0 END), 0) AS food_donated
                FROM surplus_food WHERE recipient_email = ?
                """,
                (user["email"],)
            ).fetchone()
        else:
            donation_stats = conn.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN status IN ('Donated', 'Completed') THEN 1 ELSE 0 END) AS completed,
                       COALESCE(SUM(CASE
                           WHEN status IN ('Donated', 'Completed')
                            AND LOWER(COALESCE(quantity_unit, '')) = 'kg'
                           THEN quantity ELSE 0 END), 0) AS food_donated
                FROM surplus_food WHERE user_email = ?
                """,
                (user["email"],)
            ).fetchone()
        recent_predictions = conn.execute(
            """
            SELECT id, food_name, recommended_food, predicted_waste, created_at
            FROM predictions WHERE user_email = ?
            ORDER BY id DESC LIMIT 5
            """,
            (user["email"],)
        ).fetchall()
        if user["user_type"] == "Recipient":
            recent_donations = conn.execute(
                """
                SELECT surplus_food.id, surplus_food.food_name, surplus_food.quantity,
                       surplus_food.quantity_unit, surplus_food.status, surplus_food.created_at,
                       surplus_food.pickup_time,
                       surplus_food.status AS donation_status,
                       donor.name AS partner_name, NULL AS actual_collected_at
                FROM surplus_food
                LEFT JOIN users AS donor ON donor.email = surplus_food.user_email
                WHERE surplus_food.recipient_email = ?
                ORDER BY surplus_food.id DESC LIMIT 5
                """,
                (user["email"],)
            ).fetchall()
        else:
            recent_donations = conn.execute(
                """
                SELECT surplus_food.id, surplus_food.food_name, surplus_food.quantity,
                       surplus_food.quantity_unit, surplus_food.status, surplus_food.created_at,
                       surplus_food.pickup_time,
                       surplus_food.status AS donation_status,
                       recipient.name AS partner_name, NULL AS actual_collected_at
                FROM surplus_food
                LEFT JOIN users AS recipient ON recipient.email = surplus_food.recipient_email
                WHERE surplus_food.user_email = ?
                ORDER BY surplus_food.id DESC LIMIT 5
                """,
                (user["email"],)
            ).fetchall()
        conn.close()
        return render_template(
            "profile.html",
            user=user,
            profile=profile_data,
            prediction_stats=prediction_stats,
            donation_stats=donation_stats,
            recent_predictions=recent_predictions,
            recent_donations=recent_donations,
            profile_missing_fields=profile_missing_fields,
            error=error,
            notice=session.pop("profile_notice", None)
        ), status

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        phone = request.form.get("phone", "").strip()
        organization_name = request.form.get("organization_name", "").strip()
        organization_type = request.form.get("organization_type", "").strip()
        contact_person = request.form.get("contact_person", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state", "").strip()
        pincode = request.form.get("pincode", "").strip()
        food_preference = request.form.get("food_preference", "").strip()
        donation_preference = request.form.get("donation_preference", "").strip()
        preferred_pickup_time = request.form.get("preferred_pickup_time", "").strip()

        if not valid_name(name):
            return render_profile("Enter a name between 2 and 50 characters.")
        if len(username) > 50 or len(phone) > 20:
            return render_profile("Username or phone number is too long.")
        if len(organization_name) > 120 or len(contact_person) > 100:
            return render_profile("Organization details are too long.")
        if any(len(value) > 200 for value in (address, city, state, pincode)):
            return render_profile("Address details are too long.")
        if organization_type not in (
            "", "Individual", "Restaurant", "Hotel", "College Canteen",
            "PG", "Hostel", "NGO", "Orphanage"
        ):
            return render_profile("Choose a valid user type.")
        if food_preference not in ("", "Vegetarian", "Non-Vegetarian", "Vegan", "Both"):
            return render_profile("Choose a valid food preference.")
        if donation_preference not in ("Donor", "Recipient", "Both"):
            return render_profile("Choose a valid donation preference.")
        if preferred_pickup_time and not re.fullmatch(r"\d{2}:\d{2}", preferred_pickup_time):
            return render_profile("Choose a valid preferred pickup time.")

        conn.execute("BEGIN IMMEDIATE")

        profile_photo = request.files.get("profile_photo")
        photo_path = profile_data.get("profile_photo_path")
        if profile_photo and profile_photo.filename:
            extension = os.path.splitext(profile_photo.filename)[1].lower()
            image_data = profile_photo.stream.read(2 * 1024 * 1024 + 1)
            signatures = {
                ".jpg": image_data.startswith(b"\xff\xd8\xff"),
                ".jpeg": image_data.startswith(b"\xff\xd8\xff"),
                ".png": image_data.startswith(b"\x89PNG\r\n\x1a\n"),
                ".webp": image_data.startswith(b"RIFF") and image_data[8:12] == b"WEBP",
            }
            if len(image_data) > 2 * 1024 * 1024:
                return render_profile("The profile photo must be 2 MB or smaller.")
            if extension not in signatures or not signatures[extension]:
                return render_profile("Upload a valid JPG, PNG, or WebP profile photo.")
            upload_folder = os.path.join(app.static_folder, "uploads", "profiles")
            os.makedirs(upload_folder, exist_ok=True)
            filename = f"{uuid.uuid4().hex}{extension}"
            with open(os.path.join(upload_folder, filename), "wb") as uploaded_file:
                uploaded_file.write(image_data)
            photo_path = f"uploads/profiles/{filename}"

        conn.execute(
            """
            UPDATE users SET name = ? WHERE id = ?
            """,
            (name, user["id"])
        )
        conn.execute(
            """
            INSERT INTO user_profiles (
                user_id, username, phone, profile_photo_path,
                organization_name, organization_type, contact_person, address,
                city, state, pincode,
                food_preference, donation_preference, pickup_available,
                delivery_available, preferred_pickup_time, notify_requests,
                notify_pickup, notify_prediction
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                phone = excluded.phone,
                profile_photo_path = excluded.profile_photo_path,
                organization_name = excluded.organization_name,
                organization_type = excluded.organization_type,
                contact_person = excluded.contact_person,
                address = excluded.address,
                city = excluded.city,
                state = excluded.state,
                pincode = excluded.pincode,
                food_preference = excluded.food_preference,
                donation_preference = excluded.donation_preference,
                pickup_available = excluded.pickup_available,
                delivery_available = excluded.delivery_available,
                preferred_pickup_time = excluded.preferred_pickup_time,
                notify_requests = excluded.notify_requests,
                notify_pickup = excluded.notify_pickup,
                notify_prediction = excluded.notify_prediction
            """,
            (
                user["id"], username, phone, photo_path,
                organization_name, organization_type, contact_person, address,
                city, state, pincode,
                food_preference, donation_preference,
                int(request.form.get("pickup_available") == "on"),
                int(request.form.get("delivery_available") == "on"),
                preferred_pickup_time,
                int(request.form.get("notify_requests") == "on"),
                int(request.form.get("notify_pickup") == "on"),
                int(request.form.get("notify_prediction") == "on")
            )
        )
        conn.commit()
        session["name"] = name
        user = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user["id"],)
        ).fetchone()
        profile_row = conn.execute(
            "SELECT * FROM user_profiles WHERE user_id = ?",
            (user["id"],)
        ).fetchone()
        profile_data = dict(profile_row)
        session["profile_notice"] = ("success", "Your profile was saved.")
        return render_profile()

    return render_profile()


@app.route("/profile/password", methods=["POST"])
def change_profile_password():
    if "email" not in session:
        return redirect("/")

    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")
    conn = get_db()
    user = conn.execute(
        "SELECT id, password FROM users WHERE email = ?",
        (session["email"],)
    ).fetchone()
    if not user or not check_password_hash(user["password"], current_password):
        conn.close()
        session["profile_notice"] = ("error", "Current password is incorrect.")
        return redirect("/profile#security")
    if len(new_password) < 8:
        conn.close()
        session["profile_notice"] = ("error", "New passwords must be at least 8 characters.")
        return redirect("/profile#security")
    if new_password != confirm_password:
        conn.close()
        session["profile_notice"] = ("error", "New password and confirmation do not match.")
        return redirect("/profile#security")

    conn.execute(
        "UPDATE users SET password = ? WHERE id = ?",
        (generate_password_hash(new_password), user["id"])
    )
    conn.commit()
    conn.close()
    session["profile_notice"] = ("success", "Your password was changed.")
    return redirect("/profile#security")


@app.route("/profile/delete", methods=["POST"])
def delete_profile_account():
    if "email" not in session:
        return redirect("/")

    if request.form.get("confirmation", "").strip() != "DELETE":
        session["profile_notice"] = ("error", "Type DELETE to confirm account deletion.")
        return redirect("/profile#account")

    conn = get_db()
    user = conn.execute(
        "SELECT id, email, password FROM users WHERE email = ?",
        (session["email"],)
    ).fetchone()
    if not user or not check_password_hash(
        user["password"], request.form.get("password", "")
    ):
        conn.close()
        session["profile_notice"] = ("error", "Password is incorrect; account was not deleted.")
        return redirect("/profile#account")

    conn.execute(
        "DELETE FROM predictions WHERE user_email = ?",
        (user["email"],)
    )
    conn.execute(
        "DELETE FROM surplus_food WHERE user_email = ? OR recipient_email = ?",
        (user["email"], user["email"])
    )
    conn.execute(
        "DELETE FROM contact_messages WHERE user_email = ?",
        (user["email"],)
    )
    conn.execute("DELETE FROM user_profiles WHERE user_id = ?", (user["id"],))
    conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
    conn.commit()
    conn.close()
    session.clear()
    return redirect("/")


@app.route("/predict", methods=["GET", "POST"])
def predict():
    if "email" not in session:
        return redirect("/")

    prediction = None
    prediction_id = None
    waste_status = None
    recommended_food = None
    expected_consumption = None
    expected_people = None
    error = None

    if request.method == "POST":
        try:
            food_prepared = float(request.form.get("food_prepared", ""))
            people_served = int(request.form.get("people_served", ""))
            previous_waste = float(request.form.get("previous_waste", ""))
            attendance = request.form.get("attendance", "")
            previous_people = int(request.form.get("previous_people", ""))
            food_name = request.form.get("food_name", "").strip()
            meal_type = request.form.get("meal_type", "")
            day_of_week = request.form.get("day_event", "")
            event_type = request.form.get("event_type", "")
            weather_condition = request.form.get("weather", "")

            if not all(math.isfinite(value) for value in (food_prepared, previous_waste)):
                error = "Enter finite numeric values."
            elif food_prepared <= 0:
                error = "Food prepared must be greater than 0."
            elif people_served <= 0:
                error = "Expected people must be greater than 0."
            elif previous_people <= 0:
                error = "Previous people served must be greater than 0."
            elif previous_waste < 0:
                error = "Previous waste cannot be negative."
            elif previous_waste > food_prepared:
                error = "Previous food waste cannot exceed previous food prepared."
            elif not food_name:
                error = "Please enter a food name."
            elif meal_type not in ["Breakfast", "Lunch", "Dinner"]:
                error = "Please select a valid meal type."
            elif day_of_week not in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]:
                error = "Please select a valid day of the week."
            elif event_type not in ["Normal Day", "Festival", "Conference", "Wedding"]:
                error = "Please select a valid event type."
            elif weather_condition not in ["Sunny", "Cloudy", "Rainy"]:
                error = "Please select a valid weather condition."
            elif attendance not in ["Low", "Normal", "High"]:
                error = "Please select a valid attendance level."
            else:
                conn = get_db()
                user = conn.execute(
                    "SELECT id FROM users WHERE email = ?",
                    (session["email"],)
                ).fetchone()
                if user is None:
                    conn.close()
                    return render_template(
                        "predict.html",
                        prediction=None,
                        prediction_id=None,
                        waste_status=None,
                        recommended_food=None,
                        expected_consumption=None,
                        expected_people=None,
                        error="Your account could not be found. Please sign in again."
                    )
                user_id = user["id"]
                conn.close()

                model_input = pd.DataFrame([{
                    "previous_food_prepared_kg": food_prepared,
                    "previous_people_served": previous_people,
                    "previous_food_waste_kg": previous_waste,
                    "expected_people": people_served,
                    "meal_type": meal_type,
                    "day_of_week": day_of_week,
                    "event_type": event_type,
                    "weather_condition": weather_condition,
                    "expected_attendance": attendance,
                }])
                result = model.predict(model_input)

                prediction = round(max(float(result[0]), 0), 2)

                waste_percentage = (prediction / food_prepared) * 100

                if waste_percentage < 10:
                    waste_status = "Low"
                elif waste_percentage < 20:
                    waste_status = "Medium"
                else:
                    waste_status = "High"

                attendance_factor = {"Low": 0.90, "Normal": 1.00, "High": 1.10}.get(attendance, 1.00)
                if previous_people > 0:
                    usable_historical_food = max(food_prepared - previous_waste, 0)
                    consumption_per_person = usable_historical_food / previous_people
                    consumption_per_person = max(0.30, min(consumption_per_person, 0.60))
                else:
                    consumption_per_person = 0.45

                expected_consumption = round(
                    people_served * consumption_per_person * attendance_factor,
                    2
                )
                recommended_food = round(
                    expected_consumption + prediction,
                    2
                )
                expected_people = people_served

                conn = get_db()
                cursor = conn.execute(
                    """
                    INSERT INTO predictions
                    (
                        food_prepared, people_served, previous_waste,
                        predicted_waste, waste_status, created_at,
                        user_email, feedback, user_id, food_name, meal_type,
                        day_of_week, event_type, weather_condition,
                        expected_attendance, previous_people_served,
                        recommended_food, expected_consumption, model_name,
                        model_version
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        food_prepared, people_served, previous_waste,
                        prediction, waste_status,
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        session["email"], "Not Reviewed", user_id, food_name,
                        meal_type, day_of_week, event_type, weather_condition,
                        attendance, previous_people, recommended_food,
                        expected_consumption, type(model).__name__,
                        sklearn.__version__
                    )
                )
                prediction_id = cursor.lastrowid
                conn.commit()
                conn.close()

        except ValueError:
            error = "Please enter valid numbers."

    return render_template(
        "predict.html",
        prediction=prediction,
        prediction_id=prediction_id,
        waste_status=waste_status,
        recommended_food=recommended_food,
        expected_consumption=expected_consumption,
        expected_people=expected_people,
        error=error
    )


@app.route("/prediction-feedback/<int:prediction_id>/<feedback>", methods=["POST"])
def prediction_feedback(prediction_id, feedback):
    wants_json = request.accept_mimetypes.best == "application/json"

    if "email" not in session:
        if wants_json:
            return jsonify({"error": "Please sign in to save prediction feedback."}), 401
        return redirect("/")

    if feedback not in ["Useful", "Not Useful"]:
        if wants_json:
            return jsonify({"error": "Invalid prediction feedback."}), 400
        return "Invalid prediction feedback.", 400

    conn = get_db()
    cursor = conn.execute(
        """
        UPDATE predictions
        SET feedback = ?
        WHERE id = ? AND user_email = ?
        """,
        (feedback, prediction_id, session["email"])
    )
    conn.commit()
    updated = cursor.rowcount == 1
    conn.close()

    if not updated:
        if wants_json:
            return jsonify({"error": "Prediction not found."}), 404
        return "Prediction not found.", 404

    if wants_json:
        return jsonify({"feedback": feedback, "message": "Thanks for your feedback."})

    return redirect("/prediction-history")


@app.route("/prediction-history")
def prediction_history():
    if "email" not in session:
        return redirect("/")

    conn = get_db()

    predictions = conn.execute(
        """
        SELECT *
        FROM predictions
        WHERE user_email = ?
        ORDER BY id DESC
        """,
        (session["email"],)
    ).fetchall()

    conn.close()
    prediction_records = [dict(item) for item in predictions]
    actuals_recorded = sum(
        item.get("actual_food_prepared") is not None
        and item.get("actual_people_served") is not None
        and item.get("actual_food_waste") is not None
        for item in prediction_records
    )
    history_stats = {
        "total": len(prediction_records),
        "recommended_food": round(
            sum(item.get("recommended_food") or 0 for item in prediction_records),
            2
        ),
        "predicted_waste": round(
            sum(item.get("predicted_waste") or 0 for item in prediction_records),
            2
        ),
        "actuals_recorded": actuals_recorded,
    }

    return render_template(
        "prediction_history.html",
        predictions=prediction_records,
        history_stats=history_stats
    )


@app.route("/prediction-history/<int:prediction_id>/actuals", methods=["POST"])
def record_prediction_actuals(prediction_id):
    if "email" not in session:
        return jsonify({"error": "Please sign in to save actual results."}), 401

    try:
        actual_food_prepared = float(request.form.get("actual_food_prepared", ""))
        actual_people_served = int(request.form.get("actual_people_served", ""))
        actual_food_waste = float(request.form.get("actual_food_waste", ""))
    except ValueError:
        return jsonify({"error": "Enter valid numbers for all actual results."}), 400

    if not all(math.isfinite(value) for value in (actual_food_prepared, actual_food_waste)):
        return jsonify({"error": "Actual food values must be finite numbers."}), 400
    if actual_food_prepared < 0 or actual_people_served < 0 or actual_food_waste < 0:
        return jsonify({"error": "Actual results cannot be negative."}), 400
    if actual_food_waste > actual_food_prepared:
        return jsonify({"error": "Actual food waste cannot exceed actual food prepared."}), 400

    conn = get_db()
    actual_recorded_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor = conn.execute(
        """
        UPDATE predictions
        SET actual_food_prepared = ?,
            actual_people_served = ?,
            actual_food_waste = ?,
            actual_recorded_at = ?
        WHERE id = ? AND user_email = ?
        """,
        (
            actual_food_prepared,
            actual_people_served,
            actual_food_waste,
            actual_recorded_at,
            prediction_id,
            session["email"]
        )
    )
    conn.commit()
    conn.close()

    if cursor.rowcount != 1:
        return jsonify({"error": "Prediction not found."}), 404

    return jsonify({
        "message": "Actual results saved successfully.",
        "actual_food_prepared": actual_food_prepared,
        "actual_people_served": actual_people_served,
        "actual_food_waste": actual_food_waste,
        "actual_recorded_at": actual_recorded_at,
    })


@app.route("/surplus", methods=["GET", "POST"])
def surplus():
    if "email" not in session:
        return redirect("/")
    user_type = session.get("user_type")
    if user_type not in ("Donor", "Recipient"):
        return "Only donor accounts can register surplus food.", 403
    if user_type == "Recipient":
        if request.method == "POST":
            return "Recipient accounts cannot register surplus food.", 403

        conn = get_db()
        recipient = conn.execute(
            """
            SELECT users.name, users.user_type, user_profiles.*
            FROM users
            LEFT JOIN user_profiles ON user_profiles.user_id = users.id
            WHERE users.email = ? AND users.user_type = 'Recipient'
            """,
            (session["email"],)
        ).fetchone()
        available_food = []
        profile_missing_fields = (
            recipient_profile_missing_fields(recipient, dict(recipient))
            if recipient else ["Recipient account details"]
        )
        if recipient and not profile_missing_fields:
            available_food = conn.execute(
                """
                SELECT surplus_food.id, surplus_food.food_name, surplus_food.quantity,
                       surplus_food.quantity_unit, surplus_food.food_category,
                       surplus_food.food_type, surplus_food.people_fed,
                       surplus_food.preparation_time,
                       surplus_food.safe_deadline, surplus_food.pickup_address,
                       surplus_food.pickup_time, surplus_food.delivery_option,
                       surplus_food.description,
                       surplus_food.photo_path, surplus_food.donor_name,
                       donor.name AS donor_account_name
                FROM surplus_food
                LEFT JOIN users AS donor ON donor.email = surplus_food.user_email
                WHERE surplus_food.user_email != ?
                  AND COALESCE(surplus_food.status, 'Available') = 'Available'
                  AND (
                      (
                          surplus_food.donation_availability = 'Specific organization'
                          AND surplus_food.recipient_email = ?
                      )
                      OR (
                          COALESCE(surplus_food.donation_availability, 'Public') != 'Specific organization'
                          AND (
                              COALESCE(surplus_food.recipient_type, 'Any organization') = 'Any organization'
                              OR (
                                  ? IN ('NGO', 'Orphanage')
                                  AND surplus_food.recipient_type = ?
                              )
                          )
                      )
                  )
                ORDER BY surplus_food.id DESC
                """,
                (
                    session["email"],
                    session["email"],
                    recipient["organization_type"],
                    recipient["organization_type"]
                )
            ).fetchall()
        conn.close()
        return render_template(
            "surplus.html",
            user_type=user_type,
            available_food=available_food,
            profile_incomplete=bool(profile_missing_fields),
            profile_missing_fields=profile_missing_fields
        )

    def render_surplus(message=None, error=None, donation_id=None):
        conn = get_db()
        recipients = conn.execute(
            """
            SELECT users.name, users.email,
                   user_profiles.organization_type,
                   user_profiles.organization_name
            FROM users
            LEFT JOIN user_profiles ON user_profiles.user_id = users.id
            WHERE users.user_type = 'Recipient'
            ORDER BY COALESCE(user_profiles.organization_name, users.name)
            """
        ).fetchall()
        my_donations = conn.execute(
            """
            SELECT surplus_food.id, surplus_food.food_name, surplus_food.quantity,
                   surplus_food.quantity_unit, surplus_food.status, surplus_food.created_at,
                   surplus_food.pickup_time, surplus_food.recipient_email,
                   recipient.name AS recipient_account_name,
                   recipient_profile.organization_name
            FROM surplus_food
            LEFT JOIN users AS recipient ON recipient.email = surplus_food.recipient_email
            LEFT JOIN user_profiles AS recipient_profile
              ON recipient_profile.user_id = recipient.id
            WHERE surplus_food.user_email = ?
            ORDER BY surplus_food.id DESC
            LIMIT 3
            """,
            (session["email"],)
        ).fetchall()
        conn.close()
        return render_template(
            "surplus.html",
            message=message,
            error=error,
            donation_id=donation_id,
            recipients=recipients,
            my_donations=my_donations,
            user_type=user_type,
        )

    if request.method == "POST":
        form = request.form
        food_name = form.get("food_name", "").strip()
        quantity_raw = form.get("quantity", "").strip()
        people_fed_raw = form.get("people_fed", "").strip()
        preparation_date = form.get("preparation_date", "").strip()
        preparation_clock = form.get("preparation_time", "").strip()
        safe_deadline = form.get("safe_deadline", "").strip()
        category = form.get("food_category", "")
        food_type = form.get("food_type", "")
        quantity_unit = form.get("quantity_unit", "")
        storage_condition = form.get("storage_condition", "")
        packaging_status = form.get("packaging_status", "")
        food_condition = form.get("food_condition", "")
        donor_name = form.get("donor_name", "").strip()
        donor_type = form.get("donor_type", "")
        contact_number = form.get("contact_number", "").strip()
        pickup_address = form.get("pickup_address", "").strip()
        pickup_time = form.get("pickup_time", "").strip()
        delivery_option = form.get("delivery_option", "")
        recipient_type = form.get("recipient_type", "")
        donation_availability = form.get("donation_availability", "")
        recipient_email = form.get("recipient_email", "").strip()
        pickup_responsibility = form.get("pickup_responsibility", "")
        description = form.get("description", "").strip()
        special_instructions = form.get("special_instructions", "").strip()
        handling_confirmed = form.get("handling_confirmed") == "yes"

        try:
            quantity = float(quantity_raw)
            people_fed = int(people_fed_raw)
        except ValueError:
            return render_surplus(error="Enter a valid quantity and number of people.")

        valid_options = {
            "food_category": ["Cooked Food", "Fresh Produce", "Bakery", "Dairy", "Packaged Food", "Other"],
            "food_type": ["Vegetarian", "Non-Vegetarian", "Vegan", "Other"],
            "quantity_unit": ["kg", "Meals", "Litres", "Portions", "Boxes"],
            "storage_condition": ["Refrigerated", "Hot-held", "Room temperature", "Frozen", "Other"],
            "packaging_status": ["Sealed containers", "Covered containers", "Food-grade packaging", "Other"],
            "food_condition": ["Fresh & safe", "Needs prompt collection"],
            "donor_type": ["Individual", "Canteen", "Restaurant", "Caterer", "Grocery Store", "Other"],
            "delivery_option": ["NGO Pickup", "Donor Delivery"],
            "recipient_type": ["NGO", "Orphanage", "Any organization"],
            "donation_availability": ["Public", "Specific organization"],
            "pickup_responsibility": ["Recipient", "Donor"],
        }

        submitted_options = {
            "food_category": category,
            "food_type": food_type,
            "quantity_unit": quantity_unit,
            "storage_condition": storage_condition,
            "packaging_status": packaging_status,
            "food_condition": food_condition,
            "donor_type": donor_type,
            "delivery_option": delivery_option,
            "recipient_type": recipient_type,
            "donation_availability": donation_availability,
            "pickup_responsibility": pickup_responsibility,
        }

        invalid_option = any(
            submitted_options[key] not in choices
            for key, choices in valid_options.items()
        )
        if invalid_option:
            return render_surplus(error="Choose a valid option for each dropdown.")

        if (
            not food_name
            or len(food_name) > 100
            or not math.isfinite(quantity)
            or quantity <= 0
            or people_fed <= 0
        ):
            return render_surplus(error="Enter a food name, positive quantity, and people count.")

        if not donor_name or not contact_number or not pickup_address:
            return render_surplus(error="Complete the donor name, contact number, and pickup address.")

        if not preparation_date or not preparation_clock or not safe_deadline or not pickup_time:
            return render_surplus(error="Complete all preparation, safety deadline, and pickup time fields.")

        if not handling_confirmed:
            return render_surplus(error="Confirm that the food is unserved and suitable for donation.")

        try:
            prepared_at = datetime.strptime(
                f"{preparation_date}T{preparation_clock}", "%Y-%m-%dT%H:%M"
            )
            deadline_at = datetime.strptime(safe_deadline, "%Y-%m-%dT%H:%M")
        except ValueError:
            return render_surplus(error="Enter valid preparation and food safety dates.")

        now = datetime.now()
        if prepared_at > now:
            return render_surplus(error="Preparation time cannot be in the future.")
        if deadline_at <= now or deadline_at <= prepared_at:
            return render_surplus(error="The consumption deadline must be after preparation and in the future.")

        if donation_availability == "Specific organization":
            conn = get_db()
            recipient = conn.execute(
                """
                SELECT users.id, users.email, users.name,
                       user_profiles.organization_type, user_profiles.organization_name
                FROM users
                LEFT JOIN user_profiles ON user_profiles.user_id = users.id
                WHERE users.email = ? AND users.user_type = 'Recipient'
                """,
                (recipient_email,)
            ).fetchone()
            conn.close()
            if not recipient:
                return render_surplus(error="Select a registered NGO or orphanage for a specific donation.")
            if (
                recipient["organization_type"]
                and recipient_type != "Any organization"
                and recipient_type != recipient["organization_type"]
            ):
                return render_surplus(error="The selected recipient does not match the recipient type.")
        else:
            recipient_email = ""

        photo = request.files.get("food_photo")
        photo_path = None
        if photo and photo.filename:
            extension = os.path.splitext(photo.filename)[1].lower()
            image_data = photo.stream.read(5 * 1024 * 1024 + 1)
            if len(image_data) > 5 * 1024 * 1024:
                return render_surplus(error="The food photo must be 5 MB or smaller.")
            image_signatures = {
                ".jpg": image_data.startswith(b"\xff\xd8\xff"),
                ".jpeg": image_data.startswith(b"\xff\xd8\xff"),
                ".png": image_data.startswith(b"\x89PNG\r\n\x1a\n"),
                ".webp": image_data.startswith(b"RIFF") and image_data[8:12] == b"WEBP",
            }
            if extension not in image_signatures or not image_signatures[extension]:
                return render_surplus(error="Upload a valid JPG, PNG, or WebP food photo.")
            upload_folder = os.path.join(app.static_folder, "uploads", "donations")
            os.makedirs(upload_folder, exist_ok=True)
            filename = f"{uuid.uuid4().hex}{extension}"
            with open(os.path.join(upload_folder, filename), "wb") as uploaded_file:
                uploaded_file.write(image_data)
            photo_path = f"uploads/donations/{filename}"

        conn = get_db()
        cursor = conn.execute(
            """
            INSERT INTO surplus_food
            (
                food_name, quantity, preparation_time, availability, status,
                created_at, user_email, food_category, food_type, quantity_unit,
                people_fed, description, photo_path, preparation_date, safe_deadline,
                storage_condition, packaging_status, food_condition, donor_name,
                donor_type, contact_number, pickup_address, pickup_time,
                delivery_option, recipient_type, donation_availability,
                recipient_email, pickup_responsibility, special_instructions,
                handling_confirmed
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                food_name, quantity, f"{preparation_date} {preparation_clock}",
                donation_availability, "Available", now.strftime("%Y-%m-%d %H:%M:%S"),
                session["email"], category, food_type, quantity_unit, people_fed,
                description, photo_path, preparation_date, safe_deadline,
                storage_condition, packaging_status, food_condition, donor_name,
                donor_type, contact_number, pickup_address, pickup_time,
                delivery_option, recipient_type, donation_availability,
                recipient_email, pickup_responsibility,
                special_instructions
            )
        )
        donation_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return render_surplus(
            message="Surplus food donation registered successfully.",
            donation_id=f"DON{donation_id:04d}"
        )

    return render_surplus()

@app.route("/donations")
def donations():
    if "email" not in session:
        return redirect("/")

    conn = get_db()
    user = conn.execute(
        """
        SELECT users.id, users.name, users.user_type, user_profiles.organization_name,
               user_profiles.organization_type, user_profiles.phone,
               user_profiles.contact_person, user_profiles.address,
               user_profiles.city, user_profiles.state, user_profiles.pincode
        FROM users
        LEFT JOIN user_profiles ON user_profiles.user_id = users.id
        WHERE users.email = ?
        """,
        (session["email"],)
    ).fetchone()
    if not user:
        conn.close()
        session.clear()
        return redirect("/")

    if user["user_type"] == "Recipient" and recipient_profile_missing_fields(user, dict(user)):
        conn.close()
        return redirect("/surplus")

    if user["user_type"] == "Recipient":
        rows = conn.execute(
            """
            SELECT surplus_food.*, donor.name AS donor_account_name,
                   recipient.name AS recipient_account_name,
                   recipient_profile.organization_name AS recipient_organization_name
            FROM surplus_food
            LEFT JOIN users AS donor ON donor.email = surplus_food.user_email
            LEFT JOIN users AS recipient ON recipient.email = surplus_food.recipient_email
            LEFT JOIN user_profiles AS recipient_profile
              ON recipient_profile.user_id = recipient.id
            WHERE surplus_food.user_email != ?
              AND (
                  surplus_food.recipient_email = ?
                  OR (
                      COALESCE(surplus_food.status, 'Available') = 'Available'
                      AND COALESCE(surplus_food.donation_availability, 'Public') != 'Specific organization'
                      AND (
                          COALESCE(surplus_food.recipient_type, 'Any organization') = 'Any organization'
                          OR surplus_food.recipient_type = ?
                      )
                  )
              )
            ORDER BY surplus_food.id DESC
            """,
            (
                session["email"],
                session["email"],
                user["organization_type"] or ""
            )
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT surplus_food.*, donor.name AS donor_account_name,
                   recipient.name AS recipient_account_name,
                   recipient_profile.organization_name AS recipient_organization_name
            FROM surplus_food
            LEFT JOIN users AS donor ON donor.email = surplus_food.user_email
            LEFT JOIN users AS recipient ON recipient.email = surplus_food.recipient_email
            LEFT JOIN user_profiles AS recipient_profile
              ON recipient_profile.user_id = recipient.id
            WHERE surplus_food.user_email = ?
            ORDER BY surplus_food.id DESC
            """,
            (session["email"],)
        ).fetchall()

    conn.close()
    donation_records = []
    for row in rows:
        item = dict(row)
        item["donation_id"] = f"DON{item['id']:04d}"
        item["recipient_name"] = (
            item.get("recipient_organization_name")
            or item.get("recipient_account_name")
            or (
                user["organization_name"] or user["name"]
                if user["user_type"] == "Recipient" and item.get("recipient_email") == session["email"]
                else "Open to registered recipients"
            )
        )
        item["donor_name"] = item.get("donor_name") or item.get("donor_account_name") or "—"
        item["photo_url"] = (
            url_for("static", filename=item["photo_path"])
            if item.get("photo_path")
            else ""
        )
        item["handling_confirmed"] = bool(item.get("handling_confirmed"))
        item["offer_status"] = item.get("status")
        donation_records.append(item)

    in_progress_statuses = {"Requested", "Accepted", "Picked Up"}
    stats = {
        "total": len(donation_records),
        "available": sum(item["status"] == "Available" for item in donation_records),
        "in_progress": sum(item["status"] in in_progress_statuses for item in donation_records),
        "completed": sum(item["status"] in ("Donated", "Completed") for item in donation_records),
        "attention": sum(item["status"] in ("Food Expired", "Expired") for item in donation_records),
    }

    return render_template(
        "donations.html",
        donation_records=donation_records,
        stats=stats,
        user_type=user["user_type"],
        recipients=[],
        notice=session.pop("donation_notice", None)
    )


def parse_local_datetime(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def process_donation_expirations(conn):
    now = datetime.now()
    donations = conn.execute(
        """
        SELECT id, safe_deadline
        FROM surplus_food
        WHERE COALESCE(status, 'Available') NOT IN
            ('Donated', 'Completed', 'Food Expired', 'Cancelled')
        """
    ).fetchall()
    for donation in donations:
        safe_deadline = parse_local_datetime(donation["safe_deadline"])
        if safe_deadline is None or safe_deadline <= now:
            conn.execute(
                "UPDATE surplus_food SET status = 'Food Expired' WHERE id = ?",
                (donation["id"],)
            )


@app.before_request
def update_donation_expiration_state():
    if "email" not in session or request.endpoint == "static":
        return
    conn = get_db()
    process_donation_expirations(conn)
    conn.commit()
    conn.close()


@app.route("/request-donation/<int:food_id>", methods=["POST"])
def request_donation(food_id):
    if "email" not in session:
        return redirect("/")
    if session.get("user_type") != "Recipient":
        return "Only recipient accounts can take available food.", 403

    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")
    process_donation_expirations(conn)
    recipient = conn.execute(
        """
        SELECT users.name, users.email, users.user_type,
               user_profiles.organization_type, user_profiles.phone,
               user_profiles.organization_name, user_profiles.contact_person,
               user_profiles.address, user_profiles.city, user_profiles.state,
               user_profiles.pincode
        FROM users
        LEFT JOIN user_profiles ON user_profiles.user_id = users.id
        WHERE users.email = ?
        """,
        (session["email"],)
    ).fetchone()
    if recipient and recipient_profile_missing_fields(recipient, dict(recipient)):
        conn.rollback()
        conn.close()
        return redirect("/surplus")

    donation = conn.execute(
        """
        SELECT id, user_email, status, donation_availability, recipient_type,
               recipient_email, safe_deadline
        FROM surplus_food WHERE id = ?
        """,
        (food_id,)
    ).fetchone()
    safe_deadline = parse_local_datetime(donation["safe_deadline"]) if donation else None
    eligible = bool(
        recipient
        and recipient["user_type"] == "Recipient"
        and donation
        and donation["user_email"] != session["email"]
        and (
            (
                donation["donation_availability"] == "Specific organization"
                and donation["recipient_email"] == session["email"]
            )
            or (
                donation["donation_availability"] != "Specific organization"
                and (
                    (donation["recipient_type"] or "Any organization") == "Any organization"
                    or (donation["recipient_type"] or "") == (recipient["organization_type"] or "")
                )
            )
        )
    )
    if (
        not eligible
        or donation["status"] != "Available"
        or not safe_deadline
        or safe_deadline <= datetime.now()
    ):
        conn.rollback()
        conn.close()
        session["donation_notice"] = ("error", "This food is no longer available to your organization.")
        return redirect("/donations")

    updated = conn.execute(
        """
        UPDATE surplus_food
        SET recipient_email = ?, status = 'Requested'
        WHERE id = ? AND status = 'Available'
        """,
        (session["email"], food_id)
    )
    if updated.rowcount != 1:
        conn.rollback()
        conn.close()
        session["donation_notice"] = ("error", "This food has already been taken.")
        return redirect("/donations")

    conn.commit()
    conn.close()
    session["donation_notice"] = (
        "success",
        "You took this food. The donor can see your organization on the donation record."
    )
    return redirect("/donations")


@app.route("/mark-donated/<int:food_id>", methods=["POST"])
def mark_donated(food_id):
    if "email" not in session:
        return redirect("/")
    if session.get("user_type") != "Donor":
        return "Only donor accounts can complete a donation.", 403

    conn = get_db()
    cursor = conn.execute(
        """
        UPDATE surplus_food
        SET status = 'Donated'
        WHERE id = ? AND user_email = ? AND status = 'Requested'
        """,
        (food_id, session["email"])
    )
    conn.commit()
    conn.close()
    session["donation_notice"] = (
        ("success", "Donation marked as donated.")
        if cursor.rowcount == 1
        else ("error", "This donation cannot be marked as donated.")
    )
    return redirect("/donations")


@app.route("/about", methods=["GET", "POST"])
def about():
    if "email" not in session:
        return redirect("/")

    error = None
    contact_sent = request.args.get("contact") == "sent"

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        subject = request.form.get("subject", "")
        message = request.form.get("message", "").strip()
        valid_subjects = [
            "General Inquiry",
            "Food Donation",
            "NGO Partnership",
            "Technical Support",
            "Feedback",
        ]

        if not full_name or len(full_name) > 100:
            error = "Enter your name (up to 100 characters)."
        elif not valid_email(email):
            error = "Enter a valid email address."
        elif subject not in valid_subjects:
            error = "Choose a valid message subject."
        elif not message or len(message) > 2000:
            error = "Enter a message (up to 2,000 characters)."
        else:
            conn = get_db()
            conn.execute(
                """
                INSERT INTO contact_messages
                    (user_email, full_name, email, subject, message, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session["email"],
                    full_name,
                    email,
                    subject,
                    message,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                )
            )
            conn.commit()
            conn.close()
            return redirect(url_for("about", contact="sent") + "#contact")

    return render_template(
        "about.html",
        error=error,
        contact_sent=contact_sent,
        current_year=datetime.now().year
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )