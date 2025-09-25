# backend/services/document_generation_service.py
import os
import json
from typing import Dict, Any
from datetime import datetime, date
from backend.services.document_service import DocumentService
from backend.services.template_service import TemplateService
from backend.services.client_service import ClientService
from config.database import DatabaseManager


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
            return value
    return str(value)


def _deep_merge(base: dict, updates: dict):
    """Recursively merge updates into base (in-place)."""
    for k, v in (updates or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_merge(base[k], v)
        elif isinstance(v, list) and isinstance(base.get(k), list):
            base[k].extend(v)
        else:
            base[k] = v
    return base


class DocumentGenerationService:
    """DOCX document generation orchestration service"""

    def __init__(self):
        self.doc_service = DocumentService()
        self.template_service = TemplateService()
        self.client_service = ClientService()
        self.db = DatabaseManager()
        self.templates_json_dir = os.path.join("templates_json")

        self.template_json_filename_map = {
            "change_of_circumstance": "change_of_circumstances.json",
            "change_of_circumstances": "change_of_circumstances.json",
            "progress_report": "progress_report.json",
            "support_plan": "support_plan_assessment.json",
            "implementation_report": "implementation_report.json",
        }

    # ------------------ helpers ------------------
    def _normalize_for_docxtpl(self, data):
        """Normalize data for docxtpl rendering."""
        if isinstance(data, dict):
            return {k: self._normalize_for_docxtpl(v) for k, v in data.items()}
        elif isinstance(data, list):
            if all(isinstance(i, dict) for i in data):
                return [self._normalize_for_docxtpl(i) for i in data]
            return ", ".join(str(self._normalize_for_docxtpl(v)) for v in data)
        elif data is None:
            return ""
        return data

    def _get_template_file(self, template_type: str) -> str:
        """Pick correct DOCX Jinja2 template file."""
        return self.template_service.get_template_path(template_type)

    def _render_to_docx(self, template_file: str, context: dict, client_id: int, template_type: str) -> str:
        """Render template into DOCX and save to /output/generated/ dir."""
        return self.doc_service.render_template(
            template_path=template_file,
            context=context,
            client_id=client_id,
            template_type=template_type
        )

    # ------------------ generate for one template ------------------
    def generate_docx_document(
        self, client_id: int, template_type: str, context: str = "", coordinator_data: dict = {}
    ):
        """
        Generate DOCX document for a client by merging all extracted_json
        entries of the same template_type.
        """
        # 1️⃣ Fetch all extracted_json for this client + template_type
        query = """
            SELECT extracted_json
            FROM client_extracted_data
            WHERE client_id = ? AND template_type = ?
            ORDER BY created_at ASC
        """
        rows = self.db.execute_query(query, (client_id, template_type))

        if not rows:
            raise ValueError(f"No extracted data found for client {client_id}, template {template_type}")

        # 2️⃣ Merge all JSONs
        merged_data = {}
        for row in rows:
            try:
                raw_json = None

                # Case 1: sqlite3.Row / dict-like
                if isinstance(row, dict) or hasattr(row, "keys"):
                    raw_json = row.get("extracted_json")

                # Case 2: tuple
                elif isinstance(row, (list, tuple)) and len(row) > 0:
                    raw_json = row[0]

                if not raw_json:
                    continue

                data = json.loads(raw_json)

                for key, value in data.items():
                    if isinstance(value, list):
                        merged_data.setdefault(key, []).extend(value)
                    elif isinstance(value, str):
                        merged_data[key] = merged_data.get(key, "") + "\n" + value
                    else:
                        merged_data[key] = value

            except Exception as e:
                print(f"⚠️ Skipping row during merge: {e}")
                continue

        # 3️⃣ Add coordinator + context
        merged_data["extra_context"] = context
        merged_data["coordinator"] = coordinator_data

        # 4️⃣ Fetch client profile
        client = self.client_service.get_client_by_id(client_id)
        if client:
            merged_data["full_name"] = client.full_name
            merged_data["ndis_number"] = client.ndis_number
            merged_data["plan_start_date"] = _format_date(client.plan_start_date)
            merged_data["plan_end_date"] = _format_date(client.plan_end_date)
            merged_data["email"] = client.email or ""
            merged_data["phone"] = client.phone or ""

        # 5️⃣ Render DOCX
        template_file = self.doc_service.get_template_path(template_type)
        output_path = self.doc_service.generate_docx_from_template(
            template_file,
            merged_data,
            f"{client_id}_{template_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )

        # 6️⃣ Save reference in DB
        insert_query = """
            INSERT INTO generated_documents
            (client_id, template_type, document_name, output_path, created_at)
            VALUES (?, ?, ?, ?, ?)
        """
        self.db.execute_insert(insert_query, (
            client_id,
            template_type,
            os.path.basename(output_path),
            output_path,
            datetime.now().isoformat()
        ))

        return {
            "document_name": os.path.basename(output_path),
            "output_path": output_path,
            "merged_json": merged_data
        }


    # ------------------ NEW: generate combined across all docs ------------------
    def generate_combined_docx(self, client_id: int, template_type: str, context: str = "", coordinator_data: dict = {}):
        """
        Merge ALL extracted JSONs for this client (all uploaded docs)
        into one combined DOCX document.
        """
        query = """
            SELECT extracted_json
            FROM client_extracted_data
            WHERE client_id = ?
            ORDER BY created_at ASC
        """
        rows = self.db.execute_query(query, (client_id,))
        if not rows:
            raise ValueError(f"No extracted data found for client {client_id}")

        merged_data = {}
        for row in rows:
            try:
                data = json.loads(row["extracted_json"])
            except Exception:
                continue
            _deep_merge(merged_data, data)

        merged_data["extra_context"] = context
        merged_data["coordinator"] = coordinator_data
        merged_data = self._normalize_for_docxtpl(merged_data)

        template_file = self._get_template_file(template_type)
        output_path = self._render_to_docx(template_file, merged_data, client_id, f"combined_{template_type}")

        insert_query = """
            INSERT INTO generated_documents
            (client_id, template_type, document_name, output_path, created_at)
            VALUES (?, ?, ?, ?, ?)
        """
        self.db.execute_insert(insert_query, (
            client_id,
            f"combined_{template_type}",
            os.path.basename(output_path),
            output_path,
            datetime.now().isoformat()
        ))

        return {
            "document_name": os.path.basename(output_path),
            "output_path": output_path,
            "merged_json": merged_data
        }
