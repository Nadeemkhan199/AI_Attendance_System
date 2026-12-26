import sqlite3
from werkzeug.security import generate_password_hash
import os

def create_database():
    db_path = os.path.join(os.path.dirname(__file__), "attendance_v2.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    print("🚀 INITIALIZING AI Attendance System DATABASE V.2...")

    # 1. USERS TABLE
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Users (
        id TEXT PRIMARY KEY,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('STUDENT', 'PROFESSOR', 'TECH', 'HOD')),
        full_name TEXT NOT NULL,
        first_name TEXT,
        last_name TEXT,
        roll_no TEXT UNIQUE,
        program TEXT,
        course TEXT,
        department TEXT,
        personal_email TEXT,
        college_email TEXT,
        phone_number TEXT
    )
    ''')

    # 2. SUBJECTS TABLE (Combined: Now includes Professor Approval Status)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Subjects (
        id TEXT PRIMARY KEY,
        subject_name TEXT NOT NULL,
        professor_id TEXT,
        status TEXT DEFAULT 'Approved',
        FOREIGN KEY(professor_id) REFERENCES Users(id)
    )
    ''')

    # 3. CLASS SCHEDULE TABLE
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Class_Schedule (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject_id TEXT NOT NULL,
        class_date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        status TEXT DEFAULT 'Scheduled',
        FOREIGN KEY(subject_id) REFERENCES Subjects(id)
    )
    ''')

    # 4. ENROLLMENTS TABLE (Combined: Already includes Pending Status)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Enrollments (
        student_id TEXT NOT NULL,
        subject_id TEXT NOT NULL,
        status TEXT DEFAULT 'Pending',
        PRIMARY KEY (student_id, subject_id),
        FOREIGN KEY(student_id) REFERENCES Users(id),
        FOREIGN KEY(subject_id) REFERENCES Subjects(id)
    )
    ''')

    # 5. ATTENDANCE RECORDS TABLE
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Attendance_Records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        schedule_id INTEGER NOT NULL,
        student_id TEXT NOT NULL,
        attendance_percentage REAL DEFAULT 0.0,
        status TEXT DEFAULT 'Absent',
        edited_by TEXT,
        edit_reason TEXT,
        FOREIGN KEY(schedule_id) REFERENCES Class_Schedule(id),
        FOREIGN KEY(student_id) REFERENCES Users(id),
        FOREIGN KEY(edited_by) REFERENCES Users(id)
    )
    ''')

    # 6. EVENT LOGS TABLE
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS Event_Logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        schedule_id INTEGER NOT NULL,
        student_id TEXT NOT NULL,
        event_type TEXT NOT NULL CHECK(event_type IN ('IN', 'OUT')),
        timestamp TEXT NOT NULL,
        penalty_applied REAL DEFAULT 0.0,
        FOREIGN KEY(schedule_id) REFERENCES Class_Schedule(id),
        FOREIGN KEY(student_id) REFERENCES Users(id)
    )
    ''')

    print("🌱 Seeding core administration accounts...")
    default_users = [
        ("HOD_001", "admin", "admin123", "HOD", "Dr.", "Nadeem"),
        ("TECH_001", "tech", "tech123", "TECH", "System", "Admin")
    ]

    for user in default_users:
        try:
            hashed_pw = generate_password_hash(user[2])
            full_name = f"{user[4]} {user[5]}"
            cursor.execute('''
            INSERT INTO Users (id, username, password_hash, role, full_name, first_name, last_name)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (user[0], user[1], hashed_pw, user[3], full_name, user[4], user[5]))
        except sqlite3.IntegrityError:
            pass 

    conn.commit()
    conn.close()
    print(f"🏁 DATABASE READY: {db_path}")

if __name__ == "__main__":
    create_database()