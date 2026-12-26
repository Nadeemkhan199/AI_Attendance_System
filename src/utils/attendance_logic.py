import time
import json
import contextlib

class SessionTracker:
    def __init__(self, class_duration_mins=60, grace_period_mins=6):
        self.class_duration_sec = class_duration_mins * 60
        self.grace_period_sec = grace_period_mins * 60
        self.students = {}
        
        self.EXIT_LIMIT = 3
        self.PENALTY_PER_EXIT = 5.0 

    def get_or_create_student(self, student_id):
        if student_id not in self.students:
            self.students[student_id] = {
                "state": "OUT",
                "last_in_time": None,
                "last_out_time": None,
                "total_time_inside": 0,
                "exit_count": 0
            }
        return self.students[student_id]

    def log_event(self, student_id, event_type):
        student = self.get_or_create_student(student_id)
        current_time = time.time()
        
        if event_type == "IN" and student["state"] == "OUT":
            student["state"] = "IN"
            student["last_in_time"] = current_time
            if student["last_out_time"] is not None:
                time_away = current_time - student["last_out_time"]
                if time_away <= self.grace_period_sec:
                    student["total_time_inside"] += time_away
            
        elif event_type == "OUT" and student["state"] == "IN":
            student["state"] = "OUT"
            student["last_out_time"] = current_time
            student["exit_count"] += 1 
            if student["last_in_time"] is not None:
                time_spent = current_time - student["last_in_time"]
                student["total_time_inside"] += time_spent

    def get_student_stats(self, student_id):
        student = self.get_or_create_student(student_id)
        total_time = student["total_time_inside"]
        
        if student["state"] == "IN" and student["last_in_time"] is not None:
            total_time += (time.time() - student["last_in_time"])
            
        raw_percentage = (total_time / self.class_duration_sec) * 100
        
        penalty = 0
        if student["exit_count"] > self.EXIT_LIMIT:
            excess_exits = student["exit_count"] - self.EXIT_LIMIT
            penalty = excess_exits * self.PENALTY_PER_EXIT
            
        final_percentage = max(0, raw_percentage - penalty)
        final_percentage = min(final_percentage, 100.0) 
        
        if final_percentage < 30: tier = 0.0
        elif final_percentage < 50: tier = 0.33
        elif final_percentage < 80: tier = 0.50
        else: tier = 1.0
            
        return final_percentage, tier, student["state"], student["exit_count"]

    def export_live_state(self, filepath="live_session.json"):
        export_data = {}
        for sid, data in self.students.items():
            pct, tier, state, exits = self.get_student_stats(sid)
            export_data[sid] = {
                "percentage": pct,
                "state": state,
                "exits": exits
            }
        
        # Sourcery Fix Applied Here
        with contextlib.suppress(Exception):
            with open(filepath, "w") as f:
                json.dump(export_data, f)