import streamlit as st
import sqlite3
import os
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "../../database/attendance_v2.db")

def student_dashboard():
    student_id = st.session_state.user['id']
    st.subheader(f"🎓 Student Portal: {st.session_state.user['full_name']}")
    st.markdown("---")
    
    tab1, tab2 = st.tabs(["📈 Overall Performance", "🕒 Detailed Crossing Logs"])
    
    # --- TAB 1: OVERALL PERFORMANCE ---
    with tab1:
        conn = sqlite3.connect(DB_PATH)
        
        # 1. Fetch aggregated attendance per subject
        subject_perf_query = '''
            SELECT s.subject_name, COUNT(ar.id) as total_classes, AVG(ar.attendance_percentage) as avg_attendance
            FROM Enrollments e
            JOIN Subjects s ON e.subject_id = s.id
            LEFT JOIN Class_Schedule cs ON s.id = cs.subject_id
            LEFT JOIN Attendance_Records ar ON cs.id = ar.schedule_id AND ar.student_id = e.student_id
            WHERE e.student_id = ?
            GROUP BY s.id
        '''
        perf_df = pd.read_sql_query(subject_perf_query, conn, params=(student_id,))
        
        if perf_df.empty:
            st.info("You are not currently enrolled in any subjects.")
        else:
            # Format the data
            perf_df['avg_attendance'] = perf_df['avg_attendance'].fillna(0) # Handle classes that haven't happened yet
            
            # Display Top KPIs
            overall_avg = perf_df['avg_attendance'].mean()
            col1, col2, col3 = st.columns(3)
            col1.metric("Overall Attendance", f"{overall_avg:.1f}%")
            col2.metric("Enrolled Subjects", len(perf_df))
            
            # Warn if attendance is below 75%
            if overall_avg < 75.0:
                col3.error("⚠️ Status: Defaulter Risk")
            else:
                col3.success("✅ Status: Safe")
                
            st.markdown("### Subject Breakdown")
            perf_df['avg_attendance'] = perf_df['avg_attendance'].apply(lambda x: f"{x:.1f}%")
            perf_df.rename(columns={'subject_name': 'Subject', 'total_classes': 'Classes Held', 'avg_attendance': 'My Attendance'}, inplace=True)
            st.dataframe(perf_df, use_container_width=True, hide_index=True)

    # --- TAB 2: DETAILED CROSSING LOGS ---
    with tab2:
        st.write("A transparent view of your exact IN/OUT times and any penalties applied.")
        
        logs_query = '''
            SELECT cs.class_date, s.subject_name, el.event_type, el.timestamp, el.penalty_applied
            FROM Event_Logs el
            JOIN Class_Schedule cs ON el.schedule_id = cs.id
            JOIN Subjects s ON cs.subject_id = s.id
            WHERE el.student_id = ?
            ORDER BY el.timestamp DESC
        '''
        logs_df = pd.read_sql_query(logs_query, conn, params=(student_id,))
        conn.close()
        
        if logs_df.empty:
            st.info("No sensor logs found. Have you attended a class yet?")
        else:
            logs_df.rename(columns={
                'class_date': 'Date', 
                'subject_name': 'Subject', 
                'event_type': 'Event', 
                'timestamp': 'Exact Time', 
                'penalty_applied': 'Penalty (%)'
            }, inplace=True)
            
            # Highlight rows where a penalty was applied
            def highlight_penalties(row):
                if pd.notnull(row['Penalty (%)']) and float(row['Penalty (%)']) > 0:
                    return ['background-color: #ffcccc'] * len(row)
                return [''] * len(row)
                
            st.dataframe(logs_df.style.apply(highlight_penalties, axis=1), use_container_width=True, hide_index=True)