# frontend/pages/profile.py
import streamlit as st
import re
from backend.services.coordinator_service import CoordinatorService
from backend.models.coordinator import CoordinatorProfileCreate

def show():
    """Display the coordinator profile page with database integration"""
    st.title("👤 Coordinator Profile")

    coordinator_service = CoordinatorService()

    # ✅ Always fetch profile from DB based on logged-in user
    auth_id = st.session_state.get("user_id")
    db_profile = coordinator_service.get_coordinator_by_auth_id(auth_id) if auth_id else None

    if db_profile and db_profile.profile_complete:
        # ✅ Profile exists AND is complete → Show profile section with edit option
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
        show_profile_section(db_profile, coordinator_service)
    else:
        # ✅ No profile OR profile incomplete → Show creation form
        show_create_profile_form(coordinator_service)


def show_profile_section(coordinator_profile, coordinator_service):
    """Show completed profile with edit option"""
    st.success("✅ Profile Complete")
    st.subheader("📋 Current Profile Information")

    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Provider Name:** {coordinator_profile.provider_name}")
        st.write(f"**Coordinator Name:** {coordinator_profile.coordinator_name}")
    with col2:
        st.write(f"**Email:** {coordinator_profile.email}")
        st.write(f"**Phone:** {coordinator_profile.phone or 'Not provided'}")

    st.write(f"**Credits Balance:** {coordinator_profile.credits_balance}")

    # Edit profile option
    if st.button("✏️ Edit Profile"):
        st.session_state.editing_profile = True
        st.rerun()

    if st.session_state.get("editing_profile", False):
        st.divider()
        show_edit_profile_form(coordinator_service, st.session_state.coordinator_profile)


def show_create_profile_form(coordinator_service):
    """Show profile creation form - user fills all details"""
    st.info("📝 Please complete your profile to access all features")
    
    with st.form("coordinator_profile_form", clear_on_submit=False):
        st.subheader("📋 Coordinator Information")

        col1, col2 = st.columns(2)
        with col1:
            provider_name = st.text_input(
                "Provider/Organization Name *", 
                key="new_provider_name",
                help="Your NDIS provider or organization name"
            )
            coordinator_name = st.text_input(
                "Your Full Name *", 
                key="new_coordinator_name",
                help="Your full name as coordinator"
            )
        with col2:
            email = st.text_input(
                "Email Address *",
                value=st.session_state.get("user_email", ""),
                disabled=True,
                key="new_email",
                help="Your login email (cannot be changed)"
            )
            phone = st.text_input(
                "Phone Number *", 
                key="new_phone",
                help="Contact phone number (8-15 digits, may start with +)"
            )

        submitted = st.form_submit_button("💾 Create Profile", type="primary", use_container_width=True)

    if submitted:
        # ✅ Validation - all fields required
        if not provider_name or not coordinator_name or not email or not phone:
            st.error("❌ Please fill in all required fields")
            return

        # ✅ Phone validation
        phone_pattern = r"^\+?\d{8,15}$"
        clean_phone = phone.replace(" ", "").replace("-", "")
        if not re.match(phone_pattern, clean_phone):
            st.error("❌ Please enter a valid phone number (8–15 digits, may start with +)")
            return

        try:
            with st.spinner("Creating your profile..."):
                profile_data = CoordinatorProfileCreate(
                    provider_name=provider_name,
                    coordinator_name=coordinator_name,
                    email=email,
                    phone=phone,
                )
                created_profile = coordinator_service.create_coordinator_profile(
                    profile_data, auth_id=st.session_state.user_id
                )
                
                # ✅ Store in session
                st.session_state.coordinator_profile = {
                    "id": created_profile.id,
                    "provider_name": created_profile.provider_name,
                    "coordinator_name": created_profile.coordinator_name,
                    "email": created_profile.email,
                    "phone": created_profile.phone,
                    "profile_complete": created_profile.profile_complete,
                    "credits_balance": created_profile.credits_balance,
                    "created_at": str(created_profile.created_at),
                    "updated_at": str(created_profile.updated_at),
                }

            st.success("✅ Profile created successfully!")
            st.balloons()
            st.info("🎉 You can now access all features! Redirecting to home...")
            
            # ✅ Redirect to home after 2 seconds
            import time
            time.sleep(2)
            st.session_state.current_page = "home"
            st.rerun()
            
        except Exception as e:
            st.error(f"❌ Error creating profile: {str(e)}")


def show_edit_profile_form(coordinator_service, current_profile):
    """Show profile editing form - with phone validation"""
    st.subheader("✏️ Edit Profile")
    
    with st.form("edit_profile_form"):
        col1, col2 = st.columns(2)
        with col1:
            provider_name = st.text_input(
                "Provider/Organization Name *", 
                value=current_profile.get("provider_name", "")
            )
            coordinator_name = st.text_input(
                "Your Full Name *", 
                value=current_profile.get("coordinator_name", "")
            )
        with col2:
            email = st.text_input(
                "Email Address *",
                value=current_profile.get("email", ""),
                disabled=True,
            )
            phone = st.text_input(
                "Phone Number *", 
                value=current_profile.get("phone", "")
            )

        col1, col2 = st.columns(2)
        submitted = col1.form_submit_button("💾 Update Profile", type="primary")
        cancelled = col2.form_submit_button("❌ Cancel")

    if cancelled:
        st.session_state.editing_profile = False
        st.rerun()

    if submitted:
        if not provider_name or not coordinator_name or not phone:
            st.error("❌ Please fill in all required fields")
            return

        # Phone validation
        phone_pattern = r"^\+?\d{8,15}$"
        clean_phone = phone.replace(" ", "").replace("-", "")
        if not re.match(phone_pattern, clean_phone):
            st.error("❌ Please enter a valid phone number (8–15 digits, may start with +)")
            return

        try:
            from config.database import DatabaseManager
            db = DatabaseManager()
            update_query = """
                UPDATE coordinator_profiles 
                SET provider_name = ?, coordinator_name = ?, phone = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """
            db.execute_query(update_query, (provider_name, coordinator_name, phone, current_profile["id"]))
            
            # Update session state
            st.session_state.coordinator_profile.update({
                "provider_name": provider_name,
                "coordinator_name": coordinator_name,
                "phone": phone
            })
            
            st.session_state.editing_profile = False
            st.success("✅ Profile updated successfully!")
            st.rerun()
        except Exception as e:
            st.error(f"❌ Error updating profile: {str(e)}")