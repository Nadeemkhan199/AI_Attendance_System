import pandas as pd
from datetime import datetime
import os

class AttendanceLogger:
    def __init__(self, log_dir="logs"):
        self.log_dir = log_dir
        # Create the logs folder if it doesn't exist
        os.makedirs(self.log_dir, exist_ok=True)
        
        # Create a new CSV file for every day
        self.date_str = datetime.now().strftime("%Y-%m-%d")
        self.file_path = os.path.join(self.log_dir, f"attendance_{self.date_str}.csv")
        
        # Keep track of who we've already seen today so we don't spam the CSV
        self.logged_names = set()

        # If today's file already exists, load the names we already logged
        if os.path.exists(self.file_path):
            df = pd.read_csv(self.file_path)
            self.logged_names = set(df['Student_ID'].tolist())
        else:
            # Create a fresh file with headers
            df = pd.DataFrame(columns=["Student_ID", "Time", "Confidence"])
            df.to_csv(self.file_path, index=False)

    def log(self, student_id, confidence):
        """Logs a student if they haven't been logged yet today."""
        if student_id != "UNKNOWN" and student_id not in self.logged_names:
            time_str = datetime.now().strftime("%H:%M:%S")
            
            # Append the new record to the CSV
            new_entry = pd.DataFrame([{
                "Student_ID": student_id, 
                "Time": time_str, 
                "Confidence": f"{confidence:.2%}"
            }])
            new_entry.to_csv(self.file_path, mode='a', header=False, index=False)
            
            # Add them to the session set
            self.logged_names.add(student_id)
            print(f"📝 SUCCESS: Logged {student_id} at {time_str}")