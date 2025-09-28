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

    # ------------------ inject client + coordinator ------------------
    def _inject_client_and_coordinator(self, merged_data: dict, client_id: int, coordinator_data: dict, context: str):
        """Adds client + coordinator info into merged_data with both nested and flat aliases."""
        merged_data["extra_context"] = context or ""

        # ✅ Flatten coordinator fields
        if coordinator_data:
            merged_data["coordinator"] = coordinator_data
            merged_data["coordinator_name"] = coordinator_data.get("coordinator_name", "")
            merged_data["provider_name"] = coordinator_data.get("provider_name", "")
            merged_data["coordinator_email"] = coordinator_data.get("email", "")
            merged_data["coordinator_phone"] = coordinator_data.get("phone", "")

        # ✅ Client profile
        client = self.client_service.get_client_by_id(client_id)
        if client:
            merged_data["full_name"] = client.full_name
            merged_data["ndis_number"] = client.ndis_number
            merged_data["plan_start_date"] = _format_date(client.plan_start_date)
            merged_data["plan_end_date"] = _format_date(client.plan_end_date)
            merged_data["email"] = client.email or ""
            merged_data["phone"] = client.phone or ""

            merged_data["participant"] = {
                "name": client.full_name,
                "ndis_number": client.ndis_number,
                "email": client.email or "",
                "phone": client.phone or "",
                "plan_start_date": _format_date(client.plan_start_date),
                "plan_end_date": _format_date(client.plan_end_date),
            }

        return merged_data

    # ------------------ generate for one template ------------------
    def generate_docx_document(
        self, client_id: int, template_type: str, context: str = "", coordinator_data: dict = {}
    ):
        """
        Generate DOCX document for a client by merging all extracted_json
        entries of the same template_type.
        """
        query = """
            SELECT extracted_json
            FROM client_extracted_data
            WHERE client_id = ? AND template_type = ?
            ORDER BY created_at ASC
        """
        rows = self.db.execute_query(query, (client_id, template_type))

        if not rows:
            raise ValueError(f"No extracted data found for client {client_id}, template {template_type}")

        merged_data = {}
        for row in rows:
            try:
                raw_json = None

                # sqlite3.Row
                if hasattr(row, "keys"):
                    raw_json = row["extracted_json"]

                # dict
                elif isinstance(row, dict):
                    raw_json = row.get("extracted_json")

                # tuple or list
                elif isinstance(row, (list, tuple)):
                    if len(row) == 1:
                        raw_json = row[0]
                    elif len(row) > 1:
                        for val in row:
                            if isinstance(val, str) and (val.strip().startswith("{") or val.strip().startswith("[")):
                                raw_json = val
                                break

                if not raw_json:
                    continue

                data = json.loads(raw_json)
                _deep_merge(merged_data, data)

            except Exception as e:
                print(f"⚠️ Skipping row during merge: {e}")
                continue

        # Inject client + coordinator info
        merged_data = self._inject_client_and_coordinator(merged_data, client_id, coordinator_data, context)

        # Normalize for docxtpl
        merged_data = self._normalize_for_docxtpl(merged_data)

        # Render DOCX
        template_file = self._get_template_file(template_type)
        output_path = self._render_to_docx(template_file, merged_data, client_id, template_type)

        # Save record in DB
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

    # ------------------ generate combined across all docs ------------------
    def generate_combined_docx(self, client_id: int, template_type: str, context: str = "", coordinator_data: dict = {}):
        """Merge ALL extracted JSONs for this client (all uploaded docs) into one combined DOCX document."""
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
                raw_json = None

                # sqlite3.Row or dict
                if isinstance(row, dict) or hasattr(row, "keys"):
                    raw_json = row.get("extracted_json") if isinstance(row, dict) else row["extracted_json"]

                # tuple or list
                elif isinstance(row, (list, tuple)):
                    # if row only has one element, it's the JSON string
                    if len(row) == 1:
                        raw_json = row[0]
                    elif len(row) > 1:
                        # try to find JSON-looking element
                        for val in row:
                            if isinstance(val, str) and (val.strip().startswith("{") or val.strip().startswith("[")):
                                raw_json = val
                                break

                if not raw_json:
                    continue

                data = json.loads(raw_json)
                _deep_merge(merged_data, data)

            except Exception as e:
                print(f"⚠️ Skipping row during merge: {e}")
                continue


        # Inject client + coordinator
        merged_data = self._inject_client_and_coordinator(merged_data, client_id, coordinator_data, context)

        # Normalize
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
