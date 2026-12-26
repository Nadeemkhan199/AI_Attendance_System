import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "../../database/attendance_v2.db")

class DatabaseLogger:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.cursor = self.conn.cursor()

    def get_active_schedule(self):
        """Finds the most relevant class happening today."""
        today = datetime.now().strftime("%Y-%m-%d")
        self.cursor.execute('''
            SELECT id, start_time, end_time FROM Class_Schedule 
            WHERE class_date = ? AND status = 'Scheduled'
            ORDER BY start_time DESC LIMIT 1
        ''', (today,))
        row = self.cursor.fetchone()
        return row[0] if row else None

    # --- NEW FUNCTION FOR BLUE BOX LOGIC ---
    def get_enrolled_students(self, schedule_id):
        """Returns a list of student IDs who are Approved for this specific class."""
        if not schedule_id: return []
        
        self.cursor.execute('''
            SELECT e.student_id
            FROM Enrollments e
            JOIN Class_Schedule cs ON e.subject_id = cs.subject_id
            WHERE cs.id = ? AND e.status = 'Approved'
        ''', (schedule_id,))
        
        # Return a simple list of IDs: ['STU_001', 'STU_002', ...]
        return [row[0] for row in self.cursor.fetchall()]

    def log_event(self, schedule_id, student_id, event_type, penalty=0.0):
        if not schedule_id: return 
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.cursor.execute('''
            INSERT INTO Event_Logs (schedule_id, student_id, event_type, timestamp, penalty_applied)
            VALUES (?, ?, ?, ?, ?)
        ''', (schedule_id, student_id, event_type, timestamp, penalty))
        self.conn.commit()

    def finalize_class_attendance(self, schedule_id, student_id, percentage, exits):
        if not schedule_id: return
        status = "Present" if percentage >= 75.0 else "Defaulter"
        
        self.cursor.execute('SELECT id FROM Attendance_Records WHERE schedule_id = ? AND student_id = ?', (schedule_id, student_id))
        exists = self.cursor.fetchone()
        
        if exists:
            self.cursor.execute('''
                UPDATE Attendance_Records 
                SET attendance_percentage = ?, status = ? WHERE id = ?
            ''', (percentage, status, exists[0]))
        else:
            self.cursor.execute('''
                INSERT INTO Attendance_Records (schedule_id, student_id, attendance_percentage, status)
                VALUES (?, ?, ?, ?)
            ''', (schedule_id, student_id, percentage, status))
        self.conn.commit()