# frontend/pages/auth.py
import streamlit as st
import re
from backend.services.auth_service import AuthService
from backend.services.coordinator_service import CoordinatorService


def show():
    st.title("🔐 CareMate Login/Signup")

    auth_service = AuthService()

    mode = st.radio("Select Option", ["Login", "Sign Up"], horizontal=True)

    if mode == "Sign Up":
        st.subheader("📝 Create a new account")
        email = st.text_input(
            "Gmail Address *",
            help="Only Gmail accounts are allowed (e.g. user@gmail.com)"
        )
        password = st.text_input("Password *", type="password")

        if st.button("Sign Up", type="primary"):
            # Validation
            if not email or not password:
                st.error("❌ Email and password required.")
            else:
                # Gmail validation only
                gmail_pattern = r'^[a-zA-Z0-9._%+-]+@gmail\.com$'
                if not re.match(gmail_pattern, email):
                    st.error("❌ Please enter a valid Gmail address (e.g. user@gmail.com)")
                    return

                try:
                    auth_service.create_user(email, password)
                    st.success("✅ Account created! Please login.")
                except Exception as e:
                    st.error(str(e))

    else:  # Login
        st.subheader("🔑 Login to your account")
        email = st.text_input("Email *")
        password = st.text_input("Password *", type="password")

        if st.button("Login", type="primary"):
            user = auth_service.authenticate_user(email, password)
            if user:
                st.session_state.authenticated = True
                st.session_state.user_id = user["id"]
                st.session_state.user_email = user["email"]

                # ✅ Check if profile exists for this user
                coordinator_service = CoordinatorService()
                profile = coordinator_service.get_coordinator_by_auth_id(user["id"])
                
                if profile:
                    # Profile exists in DB
                    st.session_state.coordinator_profile = {
                        "id": profile.id,
                        "provider_name": profile.provider_name,
                        "coordinator_name": profile.coordinator_name,
                        "email": profile.email,
                        "phone": profile.phone,
                        "profile_complete": profile.profile_complete,
                        "credits_balance": profile.credits_balance,
                        "created_at": str(profile.created_at),
                        "updated_at": str(profile.updated_at),
                    }
                else:
                    # ✅ No profile exists - user needs to create one
                    st.session_state.coordinator_profile = None

                st.session_state.current_page = "home"
                st.success("✅ Logged in successfully!")
                st.rerun()
            else:
                st.error("❌ Invalid credentials.")