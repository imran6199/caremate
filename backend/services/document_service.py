# backend/services/document_service.py
import os
from docxtpl import DocxTemplate


class DocumentService:
    """Service for handling DOCX template operations"""

    def __init__(self):
        self.base_output = os.path.join("output", "generated")
        os.makedirs(self.base_output, exist_ok=True)  # ✅ ensure folder exists

    def get_template_path(self, template_type: str) -> str:
        """Return template file path (maps DB template_type to file path)"""
        template_map = {
            "change_of_circumstance": os.path.join("templates", "docx_templates", "change_of_circumstances.docx"),
            "progress_report": os.path.join("templates", "docx_templates", "progress_report.docx"),
            "support_plan": os.path.join("templates", "docx_templates", "support_plan.docx"),
            "assessment": os.path.join("templates", "docx_templates", "assessment.docx"),
            "implementation_report": os.path.join("templates", "docx_templates", "implementation_report.docx"),
        }

        path = template_map.get(template_type)
        if not path or not os.path.exists(path):
            raise FileNotFoundError(f"Template file not found for type '{template_type}': {path}")

        return path

    def generate_docx_from_template(self, template_path: str, context_data: dict, filename: str) -> str:
        """Generate DOCX document from template and data"""
        if not os.path.exists(template_path):
            raise FileNotFoundError(f"Template file not found: {template_path}")

        # ✅ Load template
        doc = DocxTemplate(template_path)

        # ✅ Render context (placeholders in .docx like {{full_name}})
        doc.render(context_data)

        # ✅ Build output path (only .docx now)
        output_path = os.path.join(self.base_output, f"{filename}.docx")

        # ✅ Save the generated DOCX
        doc.save(output_path)

        return os.path.abspath(output_path)  # return absolute path for frontend
