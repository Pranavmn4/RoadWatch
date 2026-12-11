
from flask import Flask, render_template, request, redirect, url_for, session, flash
import cv2
from Deep_learning.detector import detect_potholes
from functools import wraps
from werkzeug.security import check_password_hash
import os
import uuid
import sqlite3
import json
import math
import urllib.request
import urllib.parse
import urllib.error

from database import DATABASE, init_db

app = Flask(__name__)

# Secret key for session management
app.secret_key = "roadwatch_local_demo_secret_change_before_deployment"

# Create upload folder
UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Initialize database
init_db()

# Radius (in meters) used to treat nearby open reports as duplicates
DUPLICATE_RADIUS_METERS = 25


def haversine_distance_meters(lat1, lon1, lat2, lon2):
    """Return great-circle distance in meters between two GPS coordinates."""
    earth_radius_m = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * earth_radius_m * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def calculate_priority(pothole_count, report_count=1):
    """Calculate priority from detected pothole count and duplicate reports."""
    if report_count >= 3 or pothole_count >= 4:
        return "High"
    if report_count == 2:
        return "High" if pothole_count >= 2 else "Medium"
    if pothole_count >= 2:
        return "Medium"
    if pothole_count == 1:
        return "Low"
    return "None"


def find_duplicate_report(cursor, latitude, longitude, radius_meters=DUPLICATE_RADIUS_METERS):
    """Find the closest unresolved report within radius_meters of the coordinates."""
    cursor.execute("""
        SELECT id, latitude, longitude, address, pothole_count, report_count
        FROM reports
        WHERE status != 'Resolved'
        ORDER BY id DESC
    """)

    closest_report = None
    closest_distance = None

    for row in cursor.fetchall():
        distance = haversine_distance_meters(
            latitude,
            longitude,
            row["latitude"],
            row["longitude"]
        )
        if distance <= radius_meters and (
            closest_distance is None or distance < closest_distance
        ):
            closest_report = row
            closest_distance = distance

    return closest_report


def reverse_geocode(latitude, longitude, timeout=3):
    """Resolve latitude/longitude into a human-readable address via Nominatim."""
    query = urllib.parse.urlencode({
        "format": "jsonv2",
        "lat": latitude,
        "lon": longitude,
        "zoom": 18,
        "addressdetails": 1
    })
    url = f"https://nominatim.openstreetmap.org/reverse?{query}"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "RoadWatch/1.0 (road-monitoring-app)"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            address = (data.get("display_name") or "").strip()
            return address or None
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None


# Role-based access control
def role_required(required_role):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            if "user_id" not in session:
                return redirect(url_for("login"))

            if session.get("role") != required_role:
                flash("You are not authorized to access this page.", "danger")
                return redirect(url_for("login"))

            return function(*args, **kwargs)

        return wrapper

    return decorator


# Homepage
@app.route("/")
def home():
    return render_template("index.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = sqlite3.connect(DATABASE)
        connection.row_factory = sqlite3.Row
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        )

        user = cursor.fetchone()
        connection.close()

        if user and check_password_hash(user["password"], password):

            session.clear()

            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect(url_for("admin"))

            elif user["role"] == "maintenance":
                return redirect(url_for("maintenance"))

            else:
                session.clear()

        flash("Invalid username or password.", "danger")

    return render_template("login.html")


# Logout
@app.route("/logout")
def logout():

    session.clear()
    flash("You have been logged out.", "success")

    return redirect(url_for("login"))


# Admin Dashboard
@app.route("/admin")
@role_required("admin")
def admin():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    cursor = connection.cursor()
    cursor.execute("SELECT * FROM reports ORDER BY created_at DESC")

    reports = cursor.fetchall()
    connection.close()

    # Prepare report locations for the map
    map_reports = []

    for report in reports:
        report_count = report["report_count"] or 1
        priority = report["priority"] or calculate_priority(
            report["pothole_count"],
            report_count
        )
        map_reports.append({
            "id": report["id"],
            "latitude": report["latitude"],
            "longitude": report["longitude"],
            "address": report["address"] or "",
            "pothole_count": report["pothole_count"],
            "report_count": report_count,
            "priority": priority,
            "status": report["status"]
        })

    return render_template(
        "admin.html",
        reports=reports,
        map_reports=json.dumps(map_reports)
    )


# Maintenance Team Dashboard
@app.route("/maintenance")
@role_required("maintenance")
def maintenance():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM reports
        WHERE status IN ('Assigned', 'In Progress')
        ORDER BY created_at DESC
    """)

    reports = cursor.fetchall()
    connection.close()

    return render_template(
        "maintenance.html",
        reports=reports
    )


# Update report status from Admin Dashboard
@app.route("/update_status", methods=["POST"])
@role_required("admin")
def update_status():

    report_id = request.form.get("report_id")
    new_status = request.form.get("status")

    # Admin cannot directly mark a report as Resolved
    allowed_statuses = [
        "Reported",
        "Verified",
        "Assigned",
        "In Progress"
    ]

    if new_status not in allowed_statuses:
        return "Invalid status selected. Only the maintenance team can resolve reports.", 400

    try:
        report_id = int(report_id)
    except (TypeError, ValueError):
        return "Invalid report ID.", 400

    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE reports
        SET status = ?
        WHERE id = ?
        AND status != 'Resolved'
    """, (new_status, report_id))

    updated_rows = cursor.rowcount

    connection.commit()
    connection.close()

    if updated_rows == 0:
        return "Report not found or already resolved.", 404

    return redirect(url_for("admin"))


# Update report status from Maintenance Dashboard
@app.route("/maintenance_update_status", methods=["POST"])
@role_required("maintenance")
def maintenance_update_status():

    report_id = request.form.get("report_id")
    new_status = request.form.get("status")
    repair_notes = request.form.get("repair_notes", "").strip()

    allowed_statuses = ["In Progress", "Resolved"]

    if new_status not in allowed_statuses:
        return "Invalid status selected.", 400

    try:
        report_id = int(report_id)
    except (TypeError, ValueError):
        return "Invalid report ID.", 400

    # Get after-repair image
    after_file = request.files.get("after_image")
    after_filename = None

    if after_file and after_file.filename:

        allowed_extensions = ["jpg", "jpeg", "png"]

        if "." not in after_file.filename:
            return "Invalid image file.", 400

        extension = after_file.filename.rsplit(".", 1)[-1].lower()

        if extension not in allowed_extensions:
            return "Please upload a JPG or PNG image.", 400

        after_filename = str(uuid.uuid4()) + "_after." + extension

        after_path = os.path.join(UPLOAD_FOLDER, after_filename)
        after_file.save(after_path)

    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    if new_status == "Resolved":

        if not after_filename:
            connection.close()
            return "Please upload an after-repair image before resolving the report.", 400

        cursor.execute("""
            UPDATE reports
            SET status = ?,
                after_image = ?,
                repair_notes = ?,
                resolved_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND status IN ('Assigned', 'In Progress')
        """, (
            new_status,
            after_filename,
            repair_notes,
            report_id
        ))

    else:

        cursor.execute("""
            UPDATE reports
            SET status = ?
            WHERE id = ?
            AND status IN ('Assigned', 'In Progress')
        """, (
            new_status,
            report_id
        ))

    updated_rows = cursor.rowcount

    connection.commit()
    connection.close()

    if updated_rows == 0:
        return "Report not found or not assigned to maintenance.", 404

    return redirect(url_for("maintenance"))


# Citizen Report Tracking
@app.route("/track", methods=["GET", "POST"])
def track():

    report = None
    searched = False

    if request.method == "POST":

        report_id = request.form.get("report_id", "").strip()
        searched = True

        if report_id.isdigit():

            connection = sqlite3.connect(DATABASE)
            connection.row_factory = sqlite3.Row

            cursor = connection.cursor()

            cursor.execute("""
                SELECT *
                FROM reports
                WHERE id = ?
            """, (int(report_id),))

            report = cursor.fetchone()

            if report and not report["address"]:
                resolved_address = reverse_geocode(
                    report["latitude"],
                    report["longitude"]
                )
                if resolved_address:
                    cursor.execute(
                        "UPDATE reports SET address = ? WHERE id = ?",
                        (resolved_address, report["id"])
                    )
                    connection.commit()
                    cursor.execute(
                        "SELECT * FROM reports WHERE id = ?",
                        (report["id"],)
                    )
                    report = cursor.fetchone()

            connection.close()

    return render_template(
        "track.html",
        report=report,
        searched=searched
    )


# Pothole detection and citizen report submission
@app.route("/detect", methods=["GET", "POST"])
def detect():

    # Display the upload page when the user visits /detect
    if request.method == "GET":
        return render_template("detect.html")

    # Check whether an image was uploaded
    if "road_image" not in request.files:
        return "No image uploaded. Please select an image."

    file = request.files["road_image"]

    if file.filename == "":
        return "No image selected."

    # Validate image extension
    allowed_extensions = ["jpg", "jpeg", "png"]

    if "." not in file.filename:
        return "Invalid image file."

    extension = file.filename.rsplit(".", 1)[-1].lower()

    if extension not in allowed_extensions:
        return "Please upload a JPG or PNG image."

    # Get GPS coordinates and optional address from the form
    latitude = request.form.get("latitude", "").strip()
    longitude = request.form.get("longitude", "").strip()
    address = request.form.get("address", "").strip() or None

    try:
        latitude = float(latitude)
        longitude = float(longitude)

        if not (-90 <= latitude <= 90):
            return "Invalid latitude value."

        if not (-180 <= longitude <= 180):
            return "Invalid longitude value."

    except (ValueError, TypeError):
        return "Please provide valid latitude and longitude."

    # Generate unique filenames
    image_id = str(uuid.uuid4())

    input_filename = image_id + "." + extension
    output_filename = image_id + "_result.jpg"

    input_path = os.path.join(UPLOAD_FOLDER, input_filename)
    output_path = os.path.join(UPLOAD_FOLDER, output_filename)

    # Save uploaded image
    file.save(input_path)

    # Run detection using our trained YOLO11n model
    detection_result = detect_potholes(
        image_path=input_path,
        confidence=0.28
    )

    # Extract detection results
    pothole_count = detection_result["total_potholes"]
    confidence_scores = [
        round(item["confidence"] * 100, 2)
        for item in detection_result["detections"]
    ]

    # Extract severity information
    severity = detection_result["severity"]
    size_summary = detection_result["size_summary"]
    detections = detection_result["detections"]

    # Save the annotated image
    saved = cv2.imwrite(
        output_path,
        detection_result["annotated_image"]
    )

    if not saved:
        raise RuntimeError("Could not save the annotated detection image.")

    if not address:
        address = reverse_geocode(latitude, longitude)

    # Save report in SQLite database (or update existing unresolved duplicate)
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()

    existing_report = find_duplicate_report(cursor, latitude, longitude)

    if existing_report is not None:
        report_id = existing_report["id"]
        report_count = (existing_report["report_count"] or 1) + 1
        updated_pothole_count = max(existing_report["pothole_count"] or 0, pothole_count)
        priority = calculate_priority(updated_pothole_count, report_count)
        updated_address = existing_report["address"] or address
        is_duplicate = True

        cursor.execute("""
            UPDATE reports
            SET report_count = ?,
                pothole_count = ?,
                priority = ?,
                address = COALESCE(address, ?)
            WHERE id = ?
        """, (
            report_count,
            updated_pothole_count,
            priority,
            updated_address,
            report_id
        ))
    else:
        report_count = 1
        priority = calculate_priority(pothole_count, report_count)
        is_duplicate = False

        cursor.execute("""
            INSERT INTO reports (
                image_filename,
                result_filename,
                latitude,
                longitude,
                address,
                pothole_count,
                confidence_scores,
                report_count,
                priority
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            input_filename,
            output_filename,
            latitude,
            longitude,
            address,
            pothole_count,
            json.dumps(confidence_scores),
            report_count,
            priority
        ))

        report_id = cursor.lastrowid

    connection.commit()
    connection.close()

    # Display results
    return render_template(
        "result.html",
        original_image=input_filename,
        result_image=output_filename,
        pothole_count=pothole_count,
        confidence_scores=confidence_scores,
        severity=severity,
        size_summary=size_summary,
        detections=detections,
        report_id=report_id,
        report_count=report_count,
        priority=priority,
        is_duplicate=is_duplicate
    )


if __name__ == "__main__":
    app.run(debug=True,port=5001)
