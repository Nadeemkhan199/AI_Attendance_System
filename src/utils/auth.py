import sqlite3
import os
from werkzeug.security import check_password_hash

# Path to the new V2 database
DB_PATH = os.path.join(os.path.dirname(__file__), "../../database/attendance_v2.db")

def verify_login(username, password):
    """Verifies credentials and returns user details if successful."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    query = "SELECT id, username, password_hash, role, full_name FROM Users WHERE username = ?"
    cursor.execute(query, (username,))
    user = cursor.fetchone()
    conn.close()

    if user and check_password_hash(user[2], password):
        return {
            "id": user[0],
            "username": user[1],
            "role": user[3],
            "full_name": user[4]
        }
    return None