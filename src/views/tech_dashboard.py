import streamlit as st
import sqlite3
import os
import pandas as pd
from datetime import datetime
import random
import string
import re
from werkzeug.security import generate_password_hash
from src.utils.enrollment_handler import process_and_save_embeddings

DB_PATH = os.path.join(os.path.dirname(__file__), "../../database/attendance_v2.db")

def generate_random_password(length=8):
    characters = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(random.choice(characters) for i in range(length))

def is_valid_email(email):
    return re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email) is not None

def is_valid_phone(phone):
    return phone.isdigit() and len(phone) == 10

def get_next_id(role="STUDENT"):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM Users WHERE role = ?", (role,))
    existing = cursor.fetchall()
    conn.close()
    
    prefix = "STU"
    if not existing:
        return f"{prefix}_001"
        
    max_num = 0
    for row in existing:
        try:
            num = int(row[0].split('_')[1])
            if num > max_num:
                max_num = num
        except: pass
    return f"{prefix}_{max_num + 1:03d}"

def tech_dashboard():
    # Initialize our temporary credentials vault for this login session
    if 'recent_creds' not in st.session_state:
        st.session_state.recent_creds = []

    st.subheader("🛠️ Technical Administration Portal")
    
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📅 Schedule Classes", "📋 Current Schedule", "👤 Add Students", "📸 Face Update", "📚 Assign Subjects"])

    # --- TAB 1 & 2: SCHEDULE CLASSES ---
    with tab1:
        st.write("Fill in the details to schedule or reschedule a class.")
        conn = sqlite3.connect(DB_PATH)
        subjects_df = pd.read_sql_query("SELECT id, subject_name FROM Subjects", conn)
        conn.close()
        
        subject_options = dict(zip(subjects_df['subject_name'], subjects_df['id'])) if not subjects_df.empty else {}

        with st.form("schedule_form"):
            selected_subject = st.selectbox("Select Subject", options=list(subject_options.keys())) if subject_options else None
            class_date = st.date_input("Class Date", value=datetime.now())
            col1, col2 = st.columns(2)
            start_time = col1.time_input("Start Time")
            end_time = col2.time_input("End Time")
            
            if st.form_submit_button("Confirm Schedule"):
                if not subject_options or not selected_subject:
                    st.error("Cannot schedule without a subject.")
                else:
                    conn = sqlite3.connect(DB_PATH)
                    cursor = conn.cursor() 
                    cursor.execute('''
                        INSERT INTO Class_Schedule (subject_id, class_date, start_time, end_time, status)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (subject_options[selected_subject], str(class_date), str(start_time), str(end_time), 'Scheduled'))
                    conn.commit()
                    conn.close()
                    st.success(f"Successfully scheduled {selected_subject} for {class_date}")

    with tab2:
        st.write("Overview of all scheduled classes.")
        conn = sqlite3.connect(DB_PATH)
        query = '''
            SELECT cs.id, s.subject_name, cs.class_date, cs.start_time, cs.end_time, cs.status
            FROM Class_Schedule cs
            JOIN Subjects s ON cs.subject_id = s.id
            ORDER BY cs.class_date DESC, cs.start_time DESC
        '''
        try: schedule_df = pd.read_sql_query(query, conn)
        except Exception: schedule_df = pd.DataFrame()
        conn.close()
        
        if not schedule_df.empty: st.dataframe(schedule_df, use_container_width=True, hide_index=True)
        else: st.info("No classes scheduled yet.")

    # --- TAB 3: ADD STUDENTS ---
    with tab3:
        st.markdown("### ➕ Create Student Account")
        st.info("💡 System ID and Username will be automatically generated upon submission.")
        
        with st.form("tech_add_student_form"):
            st.write("#### Basic Credentials")
            col3, col4 = st.columns(2)
            f_name = col3.text_input("First Name")
            l_name = col4.text_input("Last Name")

            st.write("#### Academic Details")
            col5, col6, col7 = st.columns(3)
            roll_no = col5.text_input("Roll Number")
            program = col6.selectbox("Program", ["Under Graduate (UG)", "Post Graduate (PG)", "Ph.D"])
            course = col7.text_input("Course (e.g., MCA, B.Tech)")
            dept = st.text_input("Department (e.g., Computer Science)")
            
            st.write("#### Contact Details")
            c_email, p_email = st.columns(2)
            college_email = c_email.text_input("College/University Email")
            personal_email = p_email.text_input("Personal Email")
            phone = st.text_input("Phone Number (10 digits)")

            st.write("#### 📸 Face Data Enrollment")
            st.caption("Max file size: 2MB per photo.")
            uploaded_photos = st.file_uploader("Upload Photos of the Student (min. 3 required)", type=['jpg', 'jpeg', 'png'], accept_multiple_files=True)
            
            if st.form_submit_button("Create Student & Save Face Data"):
                if not f_name or not l_name:
                    st.error("❌ First Name and Last Name are strictly required.")
                else:
                    errors = []
                    if not roll_no: errors.append("Roll Number is required.")
                    if not is_valid_email(college_email): errors.append("Invalid College Email format.")
                    if not is_valid_phone(phone): errors.append("Phone number must be exactly 10 digits.")
                    if len(uploaded_photos) < 3: errors.append("At least 3 photos are required for face enrollment.")
                    for photo in uploaded_photos:
                        if photo.size > 2 * 1024 * 1024:
                            errors.append(f"Photo '{photo.name}' exceeds the 2MB limit.")
                    
                    if errors:
                        for error in errors: st.error(f"❌ {error}")
                    else:
                        new_id = get_next_id()
                        clean_fname = f_name.strip().lower().replace(" ", "")
                        clean_roll = roll_no.strip().lower()[:5]
                        new_username = f"{clean_fname}_{clean_roll}"
                        
                        raw_password = generate_random_password()
                        hashed_pw = generate_password_hash(raw_password)
                        full_name = f"{f_name.strip()} {l_name.strip()}"
                        
                        conn = sqlite3.connect(DB_PATH)
                        cursor = conn.cursor()
                        try:
                            cursor.execute('''
                                INSERT INTO Users (id, username, password_hash, role, full_name, first_name, last_name, roll_no, program, course, department, college_email, personal_email, phone_number) 
                                VALUES (?, ?, ?, 'STUDENT', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ''', (new_id, new_username, hashed_pw, full_name, f_name, l_name, roll_no, program, course, dept, college_email, personal_email, phone))
                            conn.commit()
                            
                            with st.spinner("🤖 Account created. Analyzing facial structures..."):
                                success, msg = process_and_save_embeddings(new_id, uploaded_photos)
                            
                            if success:
                                st.success(f"✅ Student {full_name} created successfully!")
                            else:
                                st.warning(f"⚠️ Student created, BUT face enrollment failed: {msg}")
                                
                            # --- NEW: SAVE TO SESSION LOG ---
                            st.session_state.recent_creds.append({
                                "Role": "STUDENT",
                                "Name": full_name,
                                "System ID": new_id,
                                "Username": new_username,
                                "Password": raw_password
                            })

                        except sqlite3.IntegrityError:
                            st.error("Database Error: That Roll No or Username already exists.")
                        finally:
                            conn.close()

        # --- NEW: CREDENTIALS RENDER TABLE ---
        if st.session_state.recent_creds:
            st.markdown("---")
            st.markdown("### 🔑 Session Credentials Log")
            st.info("⚠️ This list will automatically clear when you log out or refresh the page. Copy it now!")
            st.dataframe(pd.DataFrame(st.session_state.recent_creds), use_container_width=True)
            if st.button("Clear Credentials List"):
                st.session_state.recent_creds = []
                st.rerun()

    # --- TAB 4: STANDALONE FACE UPDATE ---
    with tab4:
        st.markdown("### 📸 Update Existing Face Data")
        conn = sqlite3.connect(DB_PATH)
        students_df = pd.read_sql_query("SELECT id, full_name FROM Users WHERE role = 'STUDENT'", conn)
        conn.close()

        if students_df.empty:
            st.info("No students found in the database.")
        else:
            student_display = [f"{row['full_name']} ({row['id']})" for _, row in students_df.iterrows()]
            student_mapping = dict(zip(student_display, students_df['id']))
            selected_display = st.selectbox("Select Student to Update", options=student_display)
            target_student_id = student_mapping[selected_display]

            st.caption("Max file size: 2MB per photo.")
            update_photos = st.file_uploader("Upload New Photos (min. 3)", type=['jpg', 'jpeg', 'png'], accept_multiple_files=True, key="fallback_uploader")

            if st.button("Update Face Data", type="primary"):
                if len(update_photos) < 3:
                    st.error("❌ Please upload at least 3 photos.")
                else:
                    oversized = [p.name for p in update_photos if p.size > 2 * 1024 * 1024]
                    if oversized:
                        st.error(f"❌ These photos exceed 2MB: {', '.join(oversized)}")
                    else:
                        with st.spinner("🤖 Analyzing new facial structures..."):
                            success, message = process_and_save_embeddings(target_student_id, update_photos)
                            if success:
                                st.success(f"✅ {message}")
                            else:
                                st.error(f"❌ {message}")
    
    # --- TAB 5: ASSIGN SUBJECTS ---
    with tab5:
        st.write("Create and assign subjects to Professors (Requires Professor Approval).")
        conn = sqlite3.connect(DB_PATH)
        profs_df = pd.read_sql_query("SELECT id, full_name FROM Users WHERE role = 'PROFESSOR'", conn)
        prof_options = dict(zip(profs_df['full_name'], profs_df['id'])) if not profs_df.empty else {}

        with st.form("tech_add_subject_form"):
            sub_id = st.text_input("Subject Code (e.g., MCA201)")
            sub_name = st.text_input("Subject Name")
            assigned_prof = st.selectbox("Assign Professor", options=list(prof_options.keys())) if prof_options else None

            if st.form_submit_button("Assign Subject"):
                if sub_id and sub_name and assigned_prof:
                    cursor = conn.cursor()
                    try:
                        # Notice we set status to 'Pending'
                        cursor.execute("INSERT INTO Subjects (id, subject_name, professor_id, status) VALUES (?, ?, ?, 'Pending')", 
                                       (sub_id, sub_name, prof_options[assigned_prof]))
                        conn.commit()
                        st.success(f"Assigned {sub_name} to {assigned_prof}. Awaiting their approval.")
                    except sqlite3.IntegrityError:
                        st.error("Subject Code already exists!")
        conn.close()