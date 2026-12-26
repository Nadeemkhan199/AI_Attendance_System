import streamlit as st
import sqlite3
import os
import pandas as pd
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "../../database/attendance_v2.db")

def prof_dashboard():
    st.subheader(f"👨‍🏫 Professor Portal: {st.session_state.user['full_name']}")
    prof_id = st.session_state.user['id']
    conn = sqlite3.connect(DB_PATH)
    
    # --- 1. SUBJECT APPROVAL NOTIFICATION AREA ---
    pending_subs_df = pd.read_sql_query("SELECT id, subject_name FROM Subjects WHERE professor_id = ? AND status = 'Pending'", conn, params=(prof_id,))
    
    if not pending_subs_df.empty:
        st.warning("⚠️ You have new subjects awaiting your approval!")
        for _, row in pending_subs_df.iterrows():
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 1, 1])
                col1.write(f"**{row['subject_name']}** ({row['id']})")
                
                if col2.button("✅ Accept", key=f"acc_{row['id']}", use_container_width=True):
                    cursor = conn.cursor()
                    cursor.execute("UPDATE Subjects SET status = 'Approved' WHERE id = ?", (row['id'],))
                    conn.commit()
                    st.rerun()
                    
                if col3.button("❌ Reject", key=f"rej_{row['id']}", use_container_width=True):
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM Subjects WHERE id = ?", (row['id'],))
                    conn.commit()
                    st.rerun()
        st.markdown("---")

    # --- 2. ACTIVE SUBJECT CONTEXT ---
    # Only load subjects that the professor has actually approved
    subjects_df = pd.read_sql_query("SELECT id, subject_name FROM Subjects WHERE professor_id = ? AND status = 'Approved'", conn, params=(prof_id,))
    
    if subjects_df.empty:
        st.info("You currently have no active subjects. Await assignment from the HOD/Tech.")
        conn.close()
        return

    subject_options = dict(zip(subjects_df['subject_name'], subjects_df['id']))
    selected_subject_name = st.selectbox("Active Subject Context", options=list(subject_options.keys()))
    selected_subject_id = subject_options[selected_subject_name]
    st.markdown("---")

    # --- TABS PORTAL ---
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Live Class", "🚪 Roster Approvals", "📈 Student Analytics", "✏️ Overrides"])

    # --- TAB 1: LIVE CLASS ---
    with tab1:
        st.write("Real-time attendance for today's scheduled class.")
        today_date = datetime.now().strftime("%Y-%m-%d")
        
        schedule_df = pd.read_sql_query('''
            SELECT id, start_time, end_time FROM Class_Schedule 
            WHERE subject_id = ? AND class_date = ?
        ''', conn, params=(selected_subject_id, today_date))
        
        if schedule_df.empty:
            st.info(f"No classes scheduled for {selected_subject_name} today.")
        else:
            schedule_id = schedule_df.iloc[0]['id']
            st.success(f"Class Active: {schedule_df.iloc[0]['start_time']} - {schedule_df.iloc[0]['end_time']}")
            
            attendance_df = pd.read_sql_query('''
                SELECT u.full_name as 'Student Name', ar.attendance_percentage as 'Attendance %', ar.status as 'Status'
                FROM Attendance_Records ar
                JOIN Users u ON ar.student_id = u.id
                WHERE ar.schedule_id = ?
            ''', conn, params=(int(schedule_id),))
            
            if not attendance_df.empty:
                attendance_df['Attendance %'] = attendance_df['Attendance %'].apply(lambda x: f"{x:.1f}%")
                st.dataframe(attendance_df, use_container_width=True, hide_index=True)
            else:
                st.info("Awaiting sensor data... No students detected yet.")

    # --- TAB 2: ROSTER APPROVALS ---
    with tab2:
        st.write(f"Manage student access to **{selected_subject_name}**")
        
        st.markdown("### ⏳ Pending Requests")
        pending_df = pd.read_sql_query('''
            SELECT u.id, u.full_name FROM Enrollments e
            JOIN Users u ON e.student_id = u.id
            WHERE e.subject_id = ? AND e.status = 'Pending'
        ''', conn, params=(selected_subject_id,))
        
        if not pending_df.empty:
            pending_opts = dict(zip(pending_df['full_name'], pending_df['id']))
            col1, col2 = st.columns(2)
            student_to_review = col1.selectbox("Select Pending Student", options=list(pending_opts.keys()))
            
            app_col, rej_col = col2.columns(2)
            if app_col.button("✅ Approve"):
                cursor = conn.cursor()
                cursor.execute("UPDATE Enrollments SET status = 'Approved' WHERE student_id = ? AND subject_id = ?", (pending_opts[student_to_review], selected_subject_id))
                conn.commit()
                st.success(f"Approved {student_to_review}")
                st.rerun()
            if rej_col.button("❌ Reject"):
                cursor = conn.cursor()
                cursor.execute("DELETE FROM Enrollments WHERE student_id = ? AND subject_id = ?", (pending_opts[student_to_review], selected_subject_id))
                conn.commit()
                st.error(f"Rejected {student_to_review}")
                st.rerun()
        else:
            st.info("No pending requests.")

        st.markdown("### ✅ Active Roster")
        approved_df = pd.read_sql_query('''
            SELECT u.id as 'Student ID', u.full_name as 'Name' FROM Enrollments e
            JOIN Users u ON e.student_id = u.id
            WHERE e.subject_id = ? AND e.status = 'Approved'
        ''', conn, params=(selected_subject_id,))
        
        if not approved_df.empty:
            st.dataframe(approved_df, use_container_width=True, hide_index=True)
        else:
            st.info("No approved students in this class yet.")

    # --- TAB 3: STUDENT ANALYTICS (NEW) ---
    with tab3:
        st.write("View deep analytics and exact line-crossing logs for individual students.")
        
        # We use the approved roster to populate the dropdown
        if not approved_df.empty:
            analytics_opts = dict(zip(approved_df['Name'], approved_df['Student ID']))
            selected_analytics_student = st.selectbox("Select Student to Audit", options=list(analytics_opts.keys()))
            target_sid = analytics_opts[selected_analytics_student]
            
            # Fetch overall performance for this student in this subject
            perf_df = pd.read_sql_query('''
                SELECT COUNT(ar.id) as classes_attended, AVG(ar.attendance_percentage) as avg_att
                FROM Attendance_Records ar
                JOIN Class_Schedule cs ON ar.schedule_id = cs.id
                WHERE ar.student_id = ? AND cs.subject_id = ?
            ''', conn, params=(target_sid, selected_subject_id))
            
            col1, col2 = st.columns(2)
            classes_attended = perf_df['classes_attended'][0] if not pd.isna(perf_df['classes_attended'][0]) else 0
            avg_att = perf_df['avg_att'][0] if not pd.isna(perf_df['avg_att'][0]) else 0.0
            
            col1.metric("Classes Logged", classes_attended)
            col2.metric("Average Subject Attendance", f"{avg_att:.1f}%")
            
            st.markdown("#### 🕒 Detailed Crossing Logs")
            logs_df = pd.read_sql_query('''
                SELECT cs.class_date as 'Date', el.event_type as 'Event', el.timestamp as 'Exact Time', el.penalty_applied as 'Penalty (%)'
                FROM Event_Logs el
                JOIN Class_Schedule cs ON el.schedule_id = cs.id
                WHERE el.student_id = ? AND cs.subject_id = ?
                ORDER BY el.timestamp DESC
            ''', conn, params=(target_sid, selected_subject_id))
            
            if not logs_df.empty:
                st.dataframe(logs_df, use_container_width=True, hide_index=True)
            else:
                st.info("No sensor logs found for this student in this subject.")
        else:
            st.info("Approve students into your roster to view their analytics.")

    # --- TAB 4: MANUAL OVERRIDES ---
    with tab4:
        st.write("Manually update a student's attendance record (requires justification).")
        
        past_classes_df = pd.read_sql_query('''
            SELECT id, class_date FROM Class_Schedule 
            WHERE subject_id = ? ORDER BY class_date DESC LIMIT 10
        ''', conn, params=(selected_subject_id,))
        
        if past_classes_df.empty:
             st.info("No past classes available to edit.")
        else:
            class_options = dict(zip(past_classes_df['class_date'], past_classes_df['id']))
            with st.form("override_form"):
                sel_date = st.selectbox("Select Class Date", options=list(class_options.keys()))
                target_schedule_id = class_options[sel_date]
                
                # Fetch approved students
                students_in_class_df = pd.read_sql_query('''
                    SELECT u.id, u.full_name FROM Enrollments e
                    JOIN Users u ON e.student_id = u.id
                    WHERE e.subject_id = ? AND e.status = 'Approved'
                ''', conn, params=(selected_subject_id,))
                
                if students_in_class_df.empty:
                    st.error("No approved students to edit.")
                    st.form_submit_button("Update Record", disabled=True)
                else:
                    student_options = dict(zip(students_in_class_df['full_name'], students_in_class_df['id']))
                    sel_student = st.selectbox("Select Student", options=list(student_options.keys()))
                    
                    col1, col2 = st.columns(2)
                    new_status = col1.selectbox("New Status", options=["Present", "Absent", "Excused", "Defaulter"])
                    new_percentage = col2.number_input("New Percentage (%)", min_value=0.0, max_value=100.0, value=100.0)
                    reason = st.text_input("Reason for Edit (Required for Audit Log)", max_chars=100)
                    
                    if st.form_submit_button("Update Record"):
                        if not reason:
                            st.error("You must provide a reason for the audit log.")
                        else:
                            cursor = conn.cursor()
                            cursor.execute('SELECT id FROM Attendance_Records WHERE schedule_id = ? AND student_id = ?', 
                                           (int(target_schedule_id), student_options[sel_student]))
                            record = cursor.fetchone()
                            
                            if record:
                                cursor.execute('''
                                    UPDATE Attendance_Records
                                    SET attendance_percentage = ?, status = ?, edited_by = ?, edit_reason = ?
                                    WHERE id = ?
                                ''', (new_percentage, new_status, prof_id, reason, record[0]))
                            else:
                                cursor.execute('''
                                    INSERT INTO Attendance_Records (schedule_id, student_id, attendance_percentage, status, edited_by, edit_reason)
                                    VALUES (?, ?, ?, ?, ?, ?)
                                ''', (int(target_schedule_id), student_options[sel_student], new_percentage, new_status, prof_id, reason))
                            
                            conn.commit()
                            st.success(f"Record updated for {sel_student}.")
    conn.close()