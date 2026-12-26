import cv2
import sys
import time
from pathlib import Path
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)
sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.recognition.pipeline import AttendancePipeline
from src.utils.database import DatabaseLogger
from src.utils.attendance_logic import SessionTracker

def main():
    print("🚀 STEP 1: INITIALIZING GPU & AI MODELS (Please wait...)")
    try:
        pipeline = AttendancePipeline("embeddings/embeddings.pkl")
    except Exception as e:
        print(f"❌ PIPELINE ERROR: Make sure embeddings/embeddings.pkl exists! Error: {e}")
        return

    db_logger = DatabaseLogger()
    tracker = SessionTracker(class_duration_mins=5, grace_period_mins=1)
    
    # Check for active class and get the approved roster
    active_schedule_id = db_logger.get_active_schedule()
    enrolled_students = []
    
    if not active_schedule_id:
        print("⚠️ WARNING: No active class scheduled for today!")
    else:
        print(f"✅ LINKED TO CLASS SCHEDULE ID: {active_schedule_id}")
        enrolled_students = db_logger.get_enrolled_students(active_schedule_id)
        print(f"📋 Enrolled Roster Loaded: {len(enrolled_students)} Approved Students")
    
    previous_positions = {}
    cooldowns = {}
    COOLDOWN_TIME = 2.5 

    print("🚀 STEP 2: STARTING CAMERA SENSOR...")
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    frame_count = 0
    process_every_n_frames = 3
    last_results = []

    print("✅ SYSTEM READY. Monitoring attendance...")

    while True:
        ret, frame = cap.read()
        if not ret: continue

        frame = cv2.flip(frame, 1)
        frame_count += 1
        line_x = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) // 2

        cv2.line(frame, (line_x, 0), (line_x, 480), (0, 255, 255), 2)
        cv2.putText(frame, "OUT", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
        cv2.putText(frame, "IN", (line_x + 10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)

        if frame_count % process_every_n_frames == 0:
            try:
                results, _ = pipeline.process_frame(frame)
                last_results = results
            except Exception as e:
                pass

        current_time = time.time()

        for res in last_results:
            box = res['box']
            student_id = res['id']
            if student_id == "UNKNOWN": continue

            center_x = (box[0] + box[2]) // 2

            # --- 🟦 NEW: NOT ENROLLED LOGIC (BLUE BOX) ---
            if active_schedule_id and student_id not in enrolled_students:
                color = (255, 0, 0) # OpenCV uses BGR, so 255 Blue
                cv2.rectangle(frame, (box[0], box[1]), (box[2], box[3]), color, 2)
                cv2.putText(frame, f"{student_id} | NOT ENROLLED", (box[0], box[1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                continue # Skip the rest of the tracking logic for this person

            # --- 🟩 STANDARD IN/OUT TRACKING ---
            if student_id in previous_positions:
                in_cooldown = student_id in cooldowns and (current_time - cooldowns[student_id] < COOLDOWN_TIME)
                
                if not in_cooldown:
                    prev_x = previous_positions[student_id]
                    
                    if prev_x < line_x and center_x >= line_x:
                        tracker.log_event(student_id, "IN")
                        db_logger.log_event(active_schedule_id, student_id, "IN")
                        cooldowns[student_id] = current_time 
                        print(f"📥 {student_id} marked IN")

                    elif prev_x >= line_x and center_x < line_x:
                        tracker.log_event(student_id, "OUT")
                        _, _, _, current_exits = tracker.get_student_stats(student_id)
                        
                        penalty = 5.0 if current_exits > 3 else 0.0
                        db_logger.log_event(active_schedule_id, student_id, "OUT", penalty)
                        cooldowns[student_id] = current_time 
                        print(f"📤 {student_id} marked OUT (Total Exits: {current_exits})")

            previous_positions[student_id] = center_x
            percentage, tier, state, exits = tracker.get_student_stats(student_id)

            if exits > 3: color = (0, 0, 255) 
            elif exits == 3: color = (0, 165, 255) 
            else: color = (0, 255, 0) if state == "IN" else (200, 200, 200)

            cv2.rectangle(frame, (box[0], box[1]), (box[2], box[3]), color, 2)
            label = f"{student_id} | {percentage:.1f}% | Exits: {exits}"
            cv2.putText(frame, label, (box[0], box[1] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        if frame_count % 15 == 0:
            tracker.export_live_state()

        cv2.imshow("SYS.ATTENDANCE - SENSOR FEED", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'): 
            print("\n🛑 SHUTTING DOWN & SAVING FINAL RECORDS...")
            for sid in tracker.students.keys():
                pct, _, _, exits = tracker.get_student_stats(sid)
                db_logger.finalize_class_attendance(active_schedule_id, sid, pct, exits)
            break

    cap.release()
    cv2.destroyAllWindows()
    print("✅ SHUTDOWN COMPLETE.")

if __name__ == "__main__":
    main()