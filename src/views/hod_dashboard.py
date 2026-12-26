import streamlit as st
import sqlite3
import os
import pandas as pd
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

def get_next_id(role):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM Users WHERE role = ?", (role,))
    existing = cursor.fetchall()
    conn.close()
    
    if role == "STUDENT": prefix = "STU"
    elif role == "PROFESSOR": prefix = "PROF"
    else: prefix = "TECH"
    
    if not existing: return f"{prefix}_001"
        
    max_num = 0
    for row in existing:
        try:
            num = int(row[0].split('_')[1])
            if num > max_num: max_num = num
        except: pass
    return f"{prefix}_{max_num + 1:03d}"

def hod_dashboard():
    # Initialize our temporary credentials vault for this login session
    if 'recent_creds' not in st.session_state:
        st.session_state.recent_creds = []

    st.subheader("🏛️ HOD Command & Control Center")
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📚 Subjects", "👥 Subject Assignments", "📑 Reports", "👤 Manage Users", "📸 Update Face Data"])
    
    # --- TAB 1, 2, 3: SUBJECTS, ASSIGNMENTS, REPORTS ---
    with tab1:
        st.write("Add and assign subjects to Professors.")
        conn = sqlite3.connect(DB_PATH)
        profs_df = pd.read_sql_query("SELECT id, full_name FROM Users WHERE role = 'PROFESSOR'", conn)
        prof_options = dict(zip(profs_df['full_name'], profs_df['id'])) if not profs_df.empty else {}

        with st.form("add_subject_form"):
            sub_id = st.text_input("Subject Code (e.g., MCA201)")
            sub_name = st.text_input("Subject Name")
            assigned_prof = st.selectbox("Assign Professor", options=list(prof_options.keys())) if prof_options else None
            if st.form_submit_button("Add Subject") and sub_id and sub_name and assigned_prof:
                cursor = conn.cursor()
                try:
                    cursor.execute("INSERT INTO Subjects (id, subject_name, professor_id) VALUES (?, ?, ?)", 
                                   (sub_id, sub_name, prof_options[assigned_prof]))
                    conn.commit()
                    st.success(f"Added {sub_name}")
                except sqlite3.IntegrityError:
                    st.error("Subject Code already exists!")
        conn.close()

    with tab2:
        st.write("Assign students to subjects. (Requires Professor Approval)")
        conn = sqlite3.connect(DB_PATH)
        students_df = pd.read_sql_query("SELECT id, full_name FROM Users WHERE role = 'STUDENT'", conn)
        subs_df = pd.read_sql_query("SELECT id, subject_name FROM Subjects", conn)

        student_opts = dict(zip(students_df['full_name'], students_df['id'])) if not students_df.empty else {}
        sub_opts = dict(zip(subs_df['subject_name'], subs_df['id'])) if not subs_df.empty else {}

        if student_opts and sub_opts:
            with st.form("enroll_form"):
                sel_student = st.selectbox("Select Student", options=list(student_opts.keys()))
                sel_sub = st.selectbox("Select Subject", options=list(sub_opts.keys()))
                if st.form_submit_button("Request Enrollment"):
                    cursor = conn.cursor()
                    try:
                        cursor.execute("INSERT INTO Enrollments (student_id, subject_id, status) VALUES (?, ?, 'Pending')", 
                                       (student_opts[sel_student], sub_opts[sel_sub]))
                        conn.commit()
                        st.success(f"Enrollment requested for {sel_student}. Awaiting Professor approval.")
                    except sqlite3.IntegrityError:
                        st.error("Student is already assigned to this subject.")
        conn.close()

    with tab3:
        st.write("Global attendance logs.")
        conn = sqlite3.connect(DB_PATH)
        try:
            logs_df = pd.read_sql_query('''
                SELECT el.timestamp, u.full_name, s.subject_name, el.event_type, el.penalty_applied
                FROM Event_Logs el
                JOIN Users u ON el.student_id = u.id
                JOIN Class_Schedule cs ON el.schedule_id = cs.id
                JOIN Subjects s ON cs.subject_id = s.id
                ORDER BY el.timestamp DESC
            ''', conn)
            if not logs_df.empty: st.dataframe(logs_df, use_container_width=True)
            else: st.info("No logs generated yet.")
        except Exception: st.info("No logs generated yet.")
        conn.close()

    # --- TAB 4: MANAGE USERS ---
    with tab4:
        st.markdown("### 🗑️ Delete Existing User")
        conn = sqlite3.connect(DB_PATH)
        all_users_df = pd.read_sql_query("SELECT id, full_name FROM Users WHERE role != 'HOD'", conn)
        if not all_users_df.empty:
            user_to_delete = st.selectbox("Select User to Delete", options=all_users_df['full_name'].tolist())
            if st.button("Delete Selected User", type="primary"):
                uid = all_users_df.loc[all_users_df['full_name'] == user_to_delete, 'id'].values[0]
                cursor = conn.cursor()
                cursor.execute("DELETE FROM Enrollments WHERE student_id = ?", (uid,))
                cursor.execute("DELETE FROM Event_Logs WHERE student_id = ?", (uid,))
                cursor.execute("DELETE FROM Attendance_Records WHERE student_id = ?", (uid,))
                cursor.execute("DELETE FROM Users WHERE id = ?", (uid,))
                conn.commit()
                st.success(f"Deleted user: {user_to_delete}")
                st.rerun()

        st.markdown("---")
        
        st.markdown("### ➕ Create New User")
        st.info("💡 System ID and Username will be automatically generated upon submission.")
        new_role = st.selectbox("Select Role to Create", ["STUDENT", "PROFESSOR", "TECH"])
        
        with st.form("add_user_form"):
            st.write("#### Basic Credentials")
            col3, col4 = st.columns(2)
            f_name = col3.text_input("First Name")
            l_name = col4.text_input("Last Name")

            uploaded_photos = [] 

            if new_role == "STUDENT":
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
            
            submit_btn = st.form_submit_button("Create User & Generate Credentials")
            
            if submit_btn:
                if not f_name or not l_name:
                    st.error("❌ First Name and Last Name are strictly required.")
                
                elif new_role == "STUDENT":
                    errors = []
                    if not roll_no: errors.append("Roll Number is required.")
                    if not is_valid_email(college_email): errors.append("Invalid College Email format.")
                    if not is_valid_phone(phone): errors.append("Phone number must be exactly 10 digits.")
                    if len(uploaded_photos) < 3: errors.append("At least 3 photos are required for face enrollment.")
                    for photo in uploaded_photos:
                        if photo.size > 2 * 1024 * 1024: errors.append(f"Photo '{photo.name}' exceeds the 2MB limit.")
                    
                    if errors:
                        for error in errors: st.error(f"❌ {error}")
                    else:
                        new_id = get_next_id(new_role)
                        clean_fname = f_name.strip().lower().replace(" ", "")
                        clean_roll = roll_no.strip().lower()[:5]
                        new_username = f"{clean_fname}_{clean_roll}"
                        
                        raw_password = generate_random_password()
                        hashed_pw = generate_password_hash(raw_password)
                        full_name = f"{f_name.strip()} {l_name.strip()}"
                        
                        cursor = conn.cursor()
                        try:
                            cursor.execute('''
                                INSERT INTO Users (id, username, password_hash, role, full_name, first_name, last_name, roll_no, program, course, department, college_email, personal_email, phone_number) 
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ''', (new_id, new_username, hashed_pw, new_role, full_name, f_name, l_name, roll_no, program, course, dept, college_email, personal_email, phone))
                            conn.commit()
                            
                            with st.spinner("🤖 Account created. Analyzing facial structures..."):
                                success, msg = process_and_save_embeddings(new_id, uploaded_photos)
                            
                            if success: st.success(f"✅ Student {full_name} created successfully!")
                            else: st.warning(f"⚠️ Student created, BUT face enrollment failed: {msg}")
                                
                            # --- NEW: SAVE TO SESSION LOG ---
                            st.session_state.recent_creds.append({
                                "Role": new_role, "Name": full_name, "System ID": new_id,
                                "Username": new_username, "Password": raw_password
                            })

                        except sqlite3.IntegrityError:
                            st.error(f"Database Error: Roll No or Username already exists.")
                            
                else:
                    new_id = get_next_id(new_role)
                    new_username = f"{f_name.strip().lower()}_{random.randint(100, 999)}"
                    raw_password = generate_random_password()
                    hashed_pw = generate_password_hash(raw_password)
                    full_name = f"{f_name.strip()} {l_name.strip()}"
                    
                    cursor = conn.cursor()
                    try:
                        cursor.execute("INSERT INTO Users (id, username, password_hash, role, full_name, first_name, last_name) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                                       (new_id, new_username, hashed_pw, new_role, full_name, f_name, l_name))
                        conn.commit()
                        st.success(f"✅ Staff {full_name} created successfully!")
                        
                        # --- NEW: SAVE TO SESSION LOG ---
                        st.session_state.recent_creds.append({
                            "Role": new_role, "Name": full_name, "System ID": new_id,
                            "Username": new_username, "Password": raw_password
                        })
                    except sqlite3.IntegrityError:
                        st.error("System ID or Username already exists.")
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

    # --- TAB 5: STANDALONE FACE UPDATE ---
    with tab5:
        st.markdown("### 📸 Update Existing Face Data")
        conn = sqlite3.connect(DB_PATH)
        students_df = pd.read_sql_query("SELECT id, full_name FROM Users WHERE role = 'STUDENT'", conn)
        conn.close()

        if students_df.empty: st.info("No students found in the database.")
        else:
            student_display = [f"{row['full_name']} ({row['id']})" for _, row in students_df.iterrows()]
            student_mapping = dict(zip(student_display, students_df['id']))
            selected_display = st.selectbox("Select Student to Update", options=student_display)
            target_student_id = student_mapping[selected_display]

            st.caption("Max file size: 2MB per photo.")
            update_photos = st.file_uploader("Upload New Photos (min. 3)", type=['jpg', 'jpeg', 'png'], accept_multiple_files=True, key="hod_fallback_uploader")

            if st.button("Update Face Data", type="primary"):
                if len(update_photos) < 3: st.error("❌ Please upload at least 3 photos.")
                else:
                    oversized = [p.name for p in update_photos if p.size > 2 * 1024 * 1024]
                    if oversized: st.error(f"❌ These photos exceed 2MB: {', '.join(oversized)}")
                    else:
                        with st.spinner("🤖 Analyzing new facial structures..."):
                            success, message = process_and_save_embeddings(target_student_id, update_photos)
                            if success: st.success(f"✅ {message}")
                            else: st.error(f"❌ {message}")