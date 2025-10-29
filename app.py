# app.py (Fixed sidebar layout)
import streamlit as st
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from frontend.pages import auth, home, profile, clients, templates, generate, editor, history, billing
from config.setting import load_config
from config.database import init_database
from backend.services.coordinator_service import CoordinatorService

st.set_page_config(
    page_title="NDIS Support Coordinator - Document Generator",
    page_icon="📋",
    layout="centered",
    initial_sidebar_state="expanded"
)

def main():
    init_database()
    config = load_config()

    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if not st.session_state.authenticated:
        auth.show()
        return  

    # Initialize session state
    if "coordinator_profile" not in st.session_state:
        st.session_state.coordinator_profile = None
    if "current_page" not in st.session_state:
        st.session_state.current_page = "home"

    # ✅ Auto-fetch profile if not loaded
    if st.session_state.coordinator_profile is None and st.session_state.get("user_id"):
        coordinator_service = CoordinatorService()
        db_profile = coordinator_service.get_coordinator_by_auth_id(st.session_state.user_id)
        if db_profile:
            st.session_state.coordinator_profile = {
                "id": db_profile.id,
                "provider_name": db_profile.provider_name,
                "coordinator_name": db_profile.coordinator_name,
                "email": db_profile.email,
                "phone": db_profile.phone,
                "profile_complete": db_profile.profile_complete,
                "credits_balance": db_profile.credits_balance,
                "created_at": str(db_profile.created_at),
                "updated_at": str(db_profile.updated_at),
            }

    # ✅ Check if profile is complete
    profile_complete = (
        st.session_state.coordinator_profile and 
        st.session_state.coordinator_profile.get("profile_complete", False)
    )

    # --- SIDEBAR ---
    with st.sidebar:
        st.write(f"👤 {st.session_state.user_email}")
        if st.button("🚪 Sign Out"):
            st.session_state.clear()
            st.success("Signed out successfully!")
            st.rerun()

        st.title("📋 NDIS Document Generator")
        st.markdown("*Support Coordination Assistant*")
        st.divider()

        # ✅ Profile status display
        if profile_complete:
            coordinator = st.session_state.coordinator_profile
            st.success("✅ Profile Complete")
            st.write(f"👤 {coordinator.get('coordinator_name')}")
            st.write(f"🏢 {coordinator.get('provider_name')}")
            st.write(f"💰 Credits: {coordinator.get('credits_balance', 0)}")
        else:
            st.warning("⚠️ Profile Setup Required")
            st.info("Complete your profile to unlock all features")

        st.divider()

        # ✅ Navigation options based on profile completion
        if not profile_complete:
            page_options = ["home", "profile"]
            st.warning("🔒 Other pages locked until profile is complete")
        else:
            page_options = ["home", "profile", "clients", "templates", "history", "billing"]

        # ✅ Sidebar navigation selector (MOVED INSIDE SIDEBAR)
        selected_page = st.selectbox(
            "Navigate:",
            options=page_options,
            index=page_options.index(st.session_state.current_page)
            if st.session_state.current_page in page_options else 0,
            format_func=lambda x: {
                "home": "🏠 Home",
                "profile": "👤 Profile",
                "clients": "👥 Clients",
                "templates": "📋 Templates",
                "history": "📚 History",
                "billing": "💳 Credits"
            }[x]
        )

        # ✅ Update session state when user switches manually
        if selected_page != st.session_state.current_page:
            st.session_state.current_page = selected_page
            st.rerun()

    # --- MAIN CONTENT AREA ---
    if st.session_state.current_page == "home":
        home.show()
    elif st.session_state.current_page == "profile":
        profile.show()
    elif st.session_state.current_page == "clients":
        if profile_complete:
            clients.show()
        else:
            st.warning("⚠️ Please complete your profile first")
    elif st.session_state.current_page == "templates":
        if profile_complete:
            templates.show()
        else:
            st.warning("⚠️ Please complete your profile first")
    elif st.session_state.current_page == "generate":
        if profile_complete:
            generate.show()
        else:
            st.warning("⚠️ Please complete your profile first")
    elif st.session_state.current_page == "editor":
        if profile_complete:
            editor.show()
        else:
            st.warning("⚠️ Please complete your profile first")
    elif st.session_state.current_page == "history":
        if profile_complete:
            history.show()
        else:
            st.warning("⚠️ Please complete your profile first")
    elif st.session_state.current_page == "billing":
        if profile_complete:
            billing.show()
        else:
            st.warning("⚠️ Please complete your profile first")

if __name__ == "__main__":
    main()
