# frontend/pages/templates.py
import streamlit as st
from backend.services.extraction_service import ExtractionService
from backend.services.document_generation_service import DocumentGenerationService
import os
import json
from config.database import DatabaseManager


def show():
    """Templates page – run extraction & generate combined document"""
    st.title("📑 Templates & Document Generation")

    if not st.session_state.get("current_client"):
        st.warning("⚠️ Please select a client first from the Clients page.")
        return

    client = st.session_state.current_client
    client_id = client["id"]
    st.subheader(f"👤 Current Client: {client['full_name']} (NDIS: {client['ndis_number']})")

    extractor = ExtractionService()
    generator = DocumentGenerationService()
    db = DatabaseManager()

    # ---- Step 1: Choose Template Type (used for schema + final DOCX style) ----
    template_type = st.selectbox(
        "📌 Select Template Type",
        ["change_of_circumstance", "progress_report", "implementation_report", "support_plan"],
        help="This determines which DOCX template/style will be used when generating",
        key="template_type_selector"  # Add key to maintain state
    )

    st.markdown("---")

    # ---- Step 2: Run Gemini Extraction for all uploaded docs ----
    st.markdown("### 🧠 Run Extraction with Gemini")

    # Use a form to isolate the extraction process and prevent page navigation
    with st.form("extraction_form", clear_on_submit=False):
        extract_submitted = st.form_submit_button(
            "⚡ Run Extraction for All Uploaded Documents", 
            type="primary"
        )
        
        if extract_submitted:
            # Force stay on templates page
            st.session_state.current_page = "templates"
            st.session_state.extraction_in_progress = True
            
            query = """
                SELECT id, raw_json, created_at
                FROM client_extracted_data
                WHERE client_id = ?
                ORDER BY created_at ASC
            """
            files = db.execute_query(query, (client_id,))

            if not files:
                st.warning("⚠️ No documents uploaded for this client.")
                st.session_state.extraction_in_progress = False
            else:
                for row in files:
                    file_id = row["id"]
                    st.subheader(f"📄 Extracting File {file_id} (Uploaded: {row['created_at']})")

                    try:
                        # Ensure we stay on templates page during extraction
                        st.session_state.current_page = "templates"
                        
                        structured_list = extractor.process_with_schema(
                            client_id=client_id,
                            template_type=template_type,
                            file_id=file_id
                        )
                        # Always handle list safely
                        if isinstance(structured_list, list) and len(structured_list) > 0:
                            structured = structured_list[0]
                        else:
                            structured = structured_list

                        with st.expander(f"View extracted data from File {file_id}"):
                            # show clean extracted data preview
                            st.json(structured.get("extracted", structured))
                        st.success(f"✅ Extraction completed for File {file_id}")    

                    except Exception as e:
                        st.error(f"❌ Error extracting File {file_id}: {e}")
                
                # Clear extraction progress flag
                st.session_state.extraction_in_progress = False

    st.markdown("---")

    # ---- Step 3: Preview merged JSON before generation ----
    st.markdown("### 🔎 Preview Merged Extracted Data")

    preview_clicked = st.button("👀 Show Merged JSON Preview")
    merged_json = {}

    if preview_clicked:
        try:
            # Force stay on templates page
            st.session_state.current_page = "templates"
            
            query = """
                SELECT extracted_json
                FROM client_extracted_data
                WHERE client_id = ? AND template_type = ?
                ORDER BY created_at ASC
            """
            rows = db.execute_query(query, (client_id, template_type))

            if not rows:
                st.warning("⚠️ No extracted JSON found for this client.")
            else:
                for row in rows:
                    try:
                        data = json.loads(row["extracted_json"])
                    except Exception:
                        continue

                    for key, value in data.items():
                        if isinstance(value, list):
                            merged_json.setdefault(key, []).extend(value)
                        elif isinstance(value, str):
                            merged_json[key] = merged_json.get(key, "") + "\n" + value
                        else:
                            merged_json[key] = value

                if merged_json:
                    st.success("✅ Merged JSON generated from all extracted docs")
                    st.json(merged_json)
                else:
                    st.warning("⚠️ No valid data found in extracted JSONs.")

        except Exception as e:
            st.error(f"❌ Error merging JSON: {e}")

    st.markdown("---")

    # ---- Step 4: Generate combined DOCX ----
    st.markdown("### 📄 Generate Combined Word Document")

    context_notes = st.text_area(
        "Add extra context (optional, applied globally)",
        key="context_notes"  # Add key to maintain state
    )
    coordinator_data = st.session_state.coordinator_profile or {}

    if st.button("📝 Generate Combined Document"):
        try:
            # Force stay on templates page
            st.session_state.current_page = "templates"
            
            result = generator.generate_combined_docx(
                client_id=client_id,
                template_type=template_type,  # still needed to decide DOCX style
                context=context_notes,
                coordinator_data=coordinator_data,
            )
            st.success(f"✅ Combined document generated: {result['document_name']}")

            if os.path.exists(result["output_path"]):
                with open(result["output_path"], "rb") as f:
                    st.download_button(
                        label=f"⬇️ Download Combined DOCX",
                        data=f,
                        file_name=os.path.basename(result["output_path"]),
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    )
        except Exception as e:
            st.error(f"❌ Error generating combined document: {e}")