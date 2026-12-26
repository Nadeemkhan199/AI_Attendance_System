import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime
import cv2
import numpy as np
import pickle
import os
import json
import contextlib
from insightface.app import FaceAnalysis

st.set_page_config(page_title="Attendance Dashboard", page_icon="📋", layout="wide")

def load_data():
    try:
        conn = sqlite3.connect("attendance.db")
        check_query = "SELECT name FROM sqlite_master WHERE type='table' AND name='daily_attendance';"
        if pd.read_sql_query(check_query, conn).empty:
            conn.close()
            return pd.DataFrame()

        query = "SELECT student_id, time, confidence FROM daily_attendance WHERE date = ?"
        today = datetime.now().strftime("%Y-%m-%d")
        df = pd.read_sql_query(query, conn, params=(today,))
        conn.close()
        return df
    except Exception:
        return pd.DataFrame()

def load_live_state():
    # Sourcery Fix Applied Here
    with contextlib.suppress(Exception):
        if os.path.exists("live_session.json"):
            with open("live_session.json", "r") as f:
                return json.load(f)
    return {}

@st.cache_resource
def load_enrollment_model():
    app = FaceAnalysis(name='buffalo_l', root='models/pretrained')
    app.prepare(ctx_id=-1, det_size=(640, 640)) 
    return app

st.title("Attendance & Tracking Dashboard")
st.markdown("Monitor candidate presence, exit counts, and line-crossing events in real-time.")

tab1, tab2 = st.tabs(["📊 Live Monitor", "👤 Enrollment"])

# TAB 1: DASHBOARD
with tab1:
    col1, col2 = st.columns([3, 1])
    with col1:
        st.write(f"**Current System Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    with col2:
        if st.button("🔄 Refresh Data", use_container_width=True):
            st.rerun()

    st.markdown("---")
    df = load_data()
    live_data = load_live_state()

    if not live_data and df.empty:
        st.info("No tracking data found for today. Awaiting sensor events.")
    else:
        st.subheader("🔴 Live Session Tracker")
        
        if live_data:
            live_rows = []
            for sid, stats in live_data.items():
                live_rows.append({
                    "Candidate ID": sid,
                    "Current Status": stats["state"],
                    "Attendance %": f"{stats['percentage']:.1f}%",
                    "Total Exits": stats["exits"]
                })
            
            live_df = pd.DataFrame(live_rows)
            
            def highlight_penalties(s):
                return ['background-color: #ffcccc' if s['Total Exits'] > 3 else '' for _ in s]
                
            st.dataframe(live_df.style.apply(highlight_penalties, axis=1), use_container_width=True, hide_index=True)
        
        st.markdown("---")
        st.subheader("🗄️ Database IN-Crossing Log")
        
        if not df.empty:
            display_df = df.rename(columns={"student_id": "Candidate ID", "time": "Crossing Time", "confidence": "Match Score"})
            display_df['Match Score'] = display_df['Match Score'].apply(lambda x: f"{float(x):.2f}" if pd.notnull(x) else "N/A")
            st.dataframe(display_df, use_container_width=True, hide_index=True)

# TAB 2: ENROLLMENT
with tab2:
    st.subheader("Register New Candidate")
    student_id = st.text_input("Candidate ID (e.g., John_Doe)")
    uploaded_file = st.file_uploader("Upload Photo", type=["jpg", "png", "jpeg"])
    
    if st.button("Process & Enroll", type="primary"):
        if not student_id or not uploaded_file:
            st.warning("Please provide both a Candidate ID and a photo.")
        else:
            with st.spinner("Extracting facial embeddings..."):
                try:
                    file_bytes = np.asarray(bytearray(uploaded_file.read()), dtype=np.uint8)
                    img = cv2.imdecode(file_bytes, 1)
                    app = load_enrollment_model()
                    faces = app.get(img)
                    
                    if len(faces) == 1:
                        embed_path = "embeddings/embeddings.pkl"
                        os.makedirs("embeddings", exist_ok=True)
                        
                        if os.path.exists(embed_path):
                            with open(embed_path, "rb") as f: embed_dict = pickle.load(f)
                        else: embed_dict = {}
                        
                        embed_dict[student_id] = faces[0].embedding
                        with open(embed_path, "wb") as f: pickle.dump(embed_dict, f)
                        st.success(f"Successfully registered candidate: {student_id}")
                    else:
                        st.error(f"Detection Error: Found {len(faces)} faces.")
                except Exception as e:
                    st.error(f"System Error: {e}")