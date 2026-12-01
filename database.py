
import sqlite3
import os
from werkzeug.security import generate_password_hash

DATABASE = os.path.join(os.path.dirname(__file__), "roadwatch.db")


def init_db():
    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_filename TEXT NOT NULL,
            result_filename TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            pothole_count INTEGER NOT NULL,
            confidence_scores TEXT,
            status TEXT DEFAULT 'Reported',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("PRAGMA table_info(reports)")
    existing_columns = [column[1] for column in cursor.fetchall()]

    if "after_image" not in existing_columns:
        cursor.execute("ALTER TABLE reports ADD COLUMN after_image TEXT")

    if "repair_notes" not in existing_columns:
        cursor.execute("ALTER TABLE reports ADD COLUMN repair_notes TEXT")

    if "resolved_at" not in existing_columns:
        cursor.execute("ALTER TABLE reports ADD COLUMN resolved_at TIMESTAMP")

    # Create users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    # Create initial admin account if it does not exist
    cursor.execute(
        "SELECT id FROM users WHERE username = ?",
        ("admin",)
    )

    if cursor.fetchone() is None:
        cursor.execute("""
            INSERT INTO users (username, password, role)
            VALUES (?, ?, ?)
        """, (
            "admin",
            generate_password_hash("Admin@123"),
            "admin"
        ))
            # Create initial maintenance account if it does not exist
    cursor.execute(
        "SELECT id FROM users WHERE username = ?",
        ("maintenance",)
    )

    if cursor.fetchone() is None:
        cursor.execute("""
            INSERT INTO users (username, password, role)
            VALUES (?, ?, ?)
        """, (
            "maintenance",
            generate_password_hash("Maint@123"),
            "maintenance"
        ))

    connection.commit()
    connection.close()

    print("RoadWatch database initialized successfully!")


if __name__ == "__main__":
    init_db()
