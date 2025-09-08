# frontend/pages/templates.py
import streamlit as st
from config.database import DatabaseManager

def show():
    """Display the templates selection page"""
    st.title("📋 Document Templates")

    # Check if client is selected
    current_client = st.session_state.get('current_client')
    if not current_client:
        st.warning("⚠️ Please select a client first.")
        if st.button("👥 Go to Clients"):
            st.session_state.current_page = 'clients'
            st.rerun()
        return

    st.info(
        f"📁 Generating document for: **{current_client['full_name']}** "
        f"(NDIS: {current_client['ndis_number']})"
    )

    # Load templates from DB
    db = DatabaseManager()
    templates = db.execute_query("SELECT * FROM document_templates ORDER BY id")

    # Show selected template
    selected_template = st.session_state.get("selected_template")
    if selected_template:
        with st.container():
            st.success(f"✅ Selected Template: **{selected_template['name']}**")
            st.write(selected_template['description'])
            if st.button("➡️ Proceed to Generate Document", type="primary", use_container_width=True):
                st.session_state.current_page = "generate"
                st.rerun()
        st.divider()

    # Display available templates
    st.subheader("📑 Available Document Templates")

    for template in templates:
        with st.container():
            col1, col2, col3 = st.columns([1, 3, 1])

            with col1:
                st.markdown("## 📄")  # You can add icons in DB if you like

            with col2:
                st.markdown(f"### {template['name']}")
                st.write(template['description'])

            with col3:
                if st.button("Select Template", key=f"select_{template['id']}", type="primary"):
                    st.session_state.selected_template = dict(template)  # store DB row
                    st.session_state.current_page = "templates"
                    st.rerun()

        st.divider()
