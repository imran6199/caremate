# frontend/pages/home.py
import streamlit as st
from backend.services.coordinator_service import CoordinatorService

def show():
    """Display the home page"""
    st.title("🏠 NDIS Support Coordinator Document Generator")

    coordinator_service = CoordinatorService()

    # ✅ Try to auto-fetch profile from DB if not in session
    if not st.session_state.get("coordinator_profile") and st.session_state.get("user_id"):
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

    # Check if profile exists and is complete
    coordinator_profile = st.session_state.get("coordinator_profile")
    
    # ✅ Profile does NOT exist OR profile_complete is False
    if not coordinator_profile or not coordinator_profile.get("profile_complete", False):
        # No profile yet or incomplete → show setup option
        st.markdown("### 👋 Welcome! Let's get you set up.")
        st.info("Please complete your coordinator profile to start generating NDIS documents.")

        if st.button("🚀 Setup Profile", type="primary", use_container_width=True):
            st.session_state.current_page = "profile"
            st.rerun()
        return

    # ✅ Profile exists AND is complete → show dashboard
    coordinator = coordinator_profile
    st.markdown(f"### Welcome back, {coordinator.get('coordinator_name', 'Coordinator')}! 👋")

    # Quick stats
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Active Clients", len(st.session_state.get("client_list", [])))
    with col2:
        st.metric("Available Credits", coordinator.get("credits_balance", 0))
    with col3:
        st.metric("Documents Generated", len(st.session_state.get("recent_documents", [])))
    with col4:
        st.metric("Templates Available", 5)

    st.divider()

    # Quick actions
    st.subheader("🚀 Quick Actions")
    action_col1, action_col2 = st.columns(2)

    with action_col1:
        st.markdown("**Client Management**")
        if st.button("👥 Manage Clients", use_container_width=True):
            st.session_state.current_page = "clients"
            st.rerun()

        if st.button("➕ Add New Client", use_container_width=True):
            st.session_state.current_page = "clients"
            st.session_state.show_create_client = True
            st.rerun()

    with action_col2:
        st.markdown("**Document Generation**")
        if st.button("📋 Browse Templates", use_container_width=True):
            st.session_state.current_page = "templates"
            st.rerun()

        if st.button("📚 View History", use_container_width=True):
            st.session_state.current_page = "history"
            st.rerun()

    st.divider()

    # Recent activity
    st.subheader("📈 Recent Activity")
    recent_docs = st.session_state.get("recent_documents", [])

    if recent_docs:
        for doc in recent_docs[-3:]:  # Show last 3 docs
            with st.expander(f"📄 {doc.get('document_name', 'Unknown Document')}"):
                st.write(f"**Client:** {doc.get('client_name', 'Unknown')}")
                st.write(f"**Template:** {doc.get('template_name', 'Unknown')}")
                st.write(f"**Generated:** {doc.get('created_at', 'Unknown')}")
                st.write(f"**Status:** {doc.get('status', 'Unknown')}")
    else:
        st.info("No recent activity yet. Create your first client and generate documents to see history here.")