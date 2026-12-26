import streamlit as st
from src.utils.auth import verify_login

# --- 🔌 IMPORTING YOUR DASHBOARDS ---
from src.views.hod_dashboard import hod_dashboard
from src.views.tech_dashboard import tech_dashboard
from src.views.prof_dashboard import prof_dashboard
from src.views.student_dashboard import student_dashboard

# --- PAGE CONFIG ---
st.set_page_config(page_title="ATTENDANCE", page_icon="📟", layout="wide")

# --- SESSION STATE INITIALIZATION ---
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None
if 'login_step' not in st.session_state:
    st.session_state.login_step = 'select_role'
if 'selected_role' not in st.session_state:
    st.session_state.selected_role = None

def logout():
    st.session_state.logged_in = False
    st.session_state.user = None
    st.session_state.login_step = 'select_role'
    st.rerun()

# --- 🔐 STEP-WISE LOGIN UI ---
if not st.session_state.logged_in:
    
    # Add vertical spacing to push the card down towards the middle
    st.markdown("<br><br><br>", unsafe_allow_html=True)
    
    # Create 3 columns. The middle one acts as our "small card"
    # The ratio [1, 1.2, 1] means the center column is slightly wider but still constrained
    col1, center_card, col3 = st.columns([1, 1.2, 1])
    
    with center_card:
        st.markdown("<h2 style='text-align: center;'>AI Attendance System</h2>", unsafe_allow_html=True)
        
        # st.container(border=True) creates a beautiful box/card outline around the UI
        with st.container(border=True):
            
            # --- STEP 1: CHOOSE OCCUPATION ---
            if st.session_state.login_step == 'select_role':
                st.markdown("<h4 style='text-align: center;'>Select Your Portal</h4>", unsafe_allow_html=True)
                st.write("") # Spacer
                
                if st.button("🏛️ Head of Department (HOD)", use_container_width=True):
                    st.session_state.selected_role = "HOD"
                    st.session_state.login_step = 'enter_credentials'
                    st.rerun()
                if st.button("🛠️ Technical Administrator", use_container_width=True):
                    st.session_state.selected_role = "TECH"
                    st.session_state.login_step = 'enter_credentials'
                    st.rerun()
                if st.button("👨‍🏫 Professor", use_container_width=True):
                    st.session_state.selected_role = "PROFESSOR"
                    st.session_state.login_step = 'enter_credentials'
                    st.rerun()
                if st.button("🎓 Student", use_container_width=True):
                    st.session_state.selected_role = "STUDENT"
                    st.session_state.login_step = 'enter_credentials'
                    st.rerun()
                    
            # --- STEP 2: ENTER CREDENTIALS ---
            elif st.session_state.login_step == 'enter_credentials':
                # Dynamically change the title based on what they clicked
                st.markdown(f"<h4 style='text-align: center;'>{st.session_state.selected_role} Login</h4>", unsafe_allow_html=True)
                
                user_input = st.text_input("Username")
                pass_input = st.text_input("Password", type="password")
                
                # Split the bottom into two buttons: Back and Login
                btn_col1, btn_col2 = st.columns(2)
                
                with btn_col1:
                    if st.button("← Back", use_container_width=True):
                        st.session_state.login_step = 'select_role'
                        st.rerun()
                        
                with btn_col2:
                    if st.button("Authenticate", type="primary", use_container_width=True):
                        user_data = verify_login(user_input, pass_input)
                        
                        if user_data:
                            # Verify they are logging into the correct door!
                            if user_data['role'] == st.session_state.selected_role:
                                st.session_state.logged_in = True
                                st.session_state.user = user_data
                                st.rerun()
                            else:
                                st.error(f"Access Denied: Your account role is {user_data['role']}, not {st.session_state.selected_role}.")
                        else:
                            st.error("Invalid username or password.")

# --- 🚀 DASHBOARD ROUTER ---
else:
    user_role = st.session_state.user['role']
    full_name = st.session_state.user['full_name']
    
    # Sidebar for universal controls
    with st.sidebar:
        st.title("🤖 AI Attendance System")
        st.write(f"User: **{full_name}**")
        st.write(f"Role: `{user_role}`")
        st.markdown("---")
        if st.button("Logout", use_container_width=True):
            logout()

    # Route to the correct view
    if user_role == "HOD":
        hod_dashboard()
    elif user_role == "TECH":
        tech_dashboard()
    elif user_role == "PROFESSOR":
        prof_dashboard()
    elif user_role == "STUDENT":
        student_dashboard()