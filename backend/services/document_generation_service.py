from typing import Dict, Any
from datetime import datetime, date
from backend.services.document_service import DocumentService
from backend.services.template_service import TemplateService
from backend.services.client_service import ClientService
from config.database import DatabaseManager
import json
import os


def _format_date(value):
    """Safely format a date or string into readable text."""
    if not value:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%d %B %Y")
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).strftime("%d %B %Y")
        except Exception:
            return value  # fallback: keep as string
    return str(value)


class DocumentGenerationService:
    """DOCX document generation orchestration service"""

    def __init__(self):
        self.doc_service = DocumentService()
        self.template_service = TemplateService()
        self.client_service = ClientService()
        self.db = DatabaseManager()

    def _prepare_template_context(
        self, client, coordinator_data: Dict[str, Any], context: str, template_type: str
    ) -> Dict[str, Any]:
        """
        Build dictionary of values for DOCX placeholders.
        Placeholders in .docx must match keys here.
        """
        return {
            # ---- Client info ----
            "full_name": client.full_name or "",
            "ndis_number": client.ndis_number or "",
            "email": client.email or "",
            "phone": client.phone or "",
            "plan_start_date": _format_date(client.plan_start_date),
            "plan_end_date": _format_date(client.plan_end_date),
            "conditions": ", ".join(client.conditions) if client.conditions else "",
            "goals_other": client.goals_other or "",

            # ---- Coordinator info ----
            "coordinator_name": coordinator_data.get("coordinator_name", ""),
            "provider_name": coordinator_data.get("provider_name", ""),
            "coordinator_email": coordinator_data.get("email", ""),
            "coordinator_phone": coordinator_data.get("phone", ""),

            # ---- Document-specific ----
            "context": context,
            "template_type": template_type,
            "generated_date": datetime.now().strftime("%d %B %Y"),
        }

    def generate_docx_document(
        self, client_id: int, template_type: str,
        context: str, coordinator_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate DOCX document from template and data (sync version)"""
        try:
            # ✅ Fetch client directly from DB
            client = self.client_service.get_client_by_id(client_id)
            if not client:
                raise ValueError(f"Client {client_id} not found in database")

            # ✅ Fetch template metadata
            template = self.template_service.get_template_by_type(template_type)
            if not template:
                raise ValueError(f"Template type {template_type} not found")

            # ✅ Get template file path
            template_path = self.doc_service.get_template_path(template_type)

            # ✅ Prepare context for placeholders
            context_data = self._prepare_template_context(
                client, coordinator_data, context, template_type
            )

            # ✅ Generate unique filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_name = client.full_name.replace(" ", "_")
            output_filename = f"{template_type}_{safe_name}_{timestamp}.docx"

            # ✅ Generate DOCX with placeholder replacement
            output_path = self.doc_service.generate_docx_from_template(
                template_path, context_data, output_filename
            )

            # ✅ Persist metadata in DB
            query = """
                INSERT INTO generated_documents
                (coordinator_id, client_id, template_id, template_type,
                 document_name, content, output_path, version, credits_used, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

            document_name = f"{template['name']} - {client.full_name}"

            content_json = {
                "context_data": context_data,
                "markdown_content": f"# {template['name']}\n\n{context}"
            }

            doc_id = self.db.execute_insert(query, (
                coordinator_data.get("id"),
                client.id,
                template["id"],
                template_type,
                document_name,
                json.dumps(content_json),
                output_path,
                1,   # version
                10,  # credits used
                "draft"
            ))

            # ✅ Return all details for frontend
            return {
                "document_id": doc_id,
                "document_name": document_name,
                "template_type": template_type,
                "client_name": client.full_name,
                "output_path": output_path,
                "context_data": context_data,
                "content": content_json["markdown_content"],
                "generated_at": datetime.now().isoformat()
            }

        except Exception as e:
            raise Exception(f"Document generation failed: {str(e)}")
