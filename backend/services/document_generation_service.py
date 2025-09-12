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
            # Support ISO strings stored in DB
            return datetime.fromisoformat(value).strftime("%d %B %Y")
        except Exception:
            return value
    return str(value)


def _deep_merge(base: dict, updates: dict):
    """Recursively merge updates into base (in-place)"""
    for k, v in (updates or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_merge(base[k], v)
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
        # location of the JSON templates that define schema placeholders
        self.templates_json_dir = os.path.join("templates_json")

        # mapping of template_type -> json filename if names differ
        self.template_json_filename_map = {
            # keep keys consistent with template_type values used across app
            "change_of_circumstance": "change_of_circumstances.json",
            "progress_report": "progress_report.json",
            "support_plan": "support_plan_assessment.json",
            "support_plan_assessment": "support_plan_assessment.json",
            "assessment": "assessment.json",
            "implementation_report": "implementation_report.json",
        }

    def _load_template_schema(self, template_type: str) -> Dict[str, Any]:
        """Load the template JSON schema to provide default keys (avoid undefined)"""
        # Try mapped filename first
        filename = self.template_json_filename_map.get(template_type) or f"{template_type}.json"
        path = os.path.join(self.templates_json_dir, filename)

        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f) or {}
            except Exception:
                return {}
        # fallback: attempt simple name
        fallback = os.path.join(self.templates_json_dir, f"{template_type}.json")
        if os.path.exists(fallback):
            try:
                with open(fallback, "r", encoding="utf-8") as f:
                    return json.load(f) or {}
            except Exception:
                return {}
        # not found -> return empty dict so placeholders don't explode
        return {}

    def _get_latest_extracted(self, client_id: int, template_type: str) -> Dict[str, Any]:
        """Fetch most recent extracted JSON for the client & template_type from client_extracted_data"""
        try:
            # 🔄 Normalize known mismatches
            normalization_map = {
                "change_of_circumstance": "change_of_circumstances",
                # add more if needed
            }
            template_type = normalization_map.get(template_type, template_type)

            query = """
                SELECT extracted_json
                FROM client_extracted_data
                WHERE client_id = ? AND template_type = ?
                ORDER BY created_at DESC
                LIMIT 1
            """
            rows = self.db.execute_query(query, (client_id, template_type))
            if rows:
                row = rows[0]
                raw = row["extracted_json"] if "extracted_json" in row.keys() else row[0]
                if raw:
                    try:
                        return json.loads(raw)
                    except Exception:
                        return {}
            return {}
        except Exception as e:
            print(f"⚠️ Error fetching extracted data: {e}")
            return {}

    def _flatten_dict(self, d, parent_key='', sep='_'):
        """Flatten nested dictionary with separator"""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(self._flatten_dict(v, new_key, sep=sep).items())
            else:
                items.append((new_key, v))
        return dict(items)

    def _prepare_template_context(
        self, client, coordinator_data: Dict[str, Any], context: str, template_type: str
    ) -> Dict[str, Any]:
        """
        Build dictionary of values for docxtpl placeholders.
        Ensures schema defaults + extracted data provide all keys (avoid undefined).
        """

        # FLAT client/coordinator context
        flat_context = {
            "full_name": client.full_name,
            "ndis_number": client.ndis_number,
            "email": client.email or "",
            "phone": client.phone or "",
            "plan_start_date": _format_date(client.plan_start_date),
            "plan_end_date": _format_date(client.plan_end_date),
            "conditions": ", ".join(client.conditions) if getattr(client, "conditions", None) else "",
            "goals_other": client.goals_other or "",
            "coordinator_name": coordinator_data.get("coordinator_name", ""),
            "provider_name": coordinator_data.get("provider_name", ""),
            "coordinator_email": coordinator_data.get("email", ""),
            "coordinator_phone": coordinator_data.get("phone", ""),
            "context": context,
            "template_type": template_type,
            "generated_date": datetime.now().strftime("%d %B %Y"),
        }

        # Nested participant/client aliases
        participant = {
            "name": client.full_name,
            "ndis_number": client.ndis_number,
            "email": client.email or "",
            "phone": client.phone or "",
            "plan_start_date": _format_date(client.plan_start_date),
            "plan_end_date": _format_date(client.plan_end_date),
            "conditions": client.conditions or [],
            "goals_other": client.goals_other or "",
        }

        provider_details = {
            "provider_name": coordinator_data.get("provider_name", ""),
            "person_completing": coordinator_data.get("coordinator_name", ""),
            "phone": coordinator_data.get("phone", ""),
            "email": coordinator_data.get("email", ""),
        }

        meta = {
            "context": context,
            "template_type": template_type,
            "generated_date": datetime.now().strftime("%d %B %Y"),
        }

        # Load schema defaults (safe base for all keys)
        schema_defaults = self._load_template_schema(template_type)
        if not isinstance(schema_defaults, dict):
            schema_defaults = {}

        # Merge extracted data into schema defaults
        extracted = self._get_latest_extracted(client.id, template_type)
        if isinstance(extracted, dict):
            candidate = extracted.get("extracted") if "extracted" in extracted else extracted
            _deep_merge(schema_defaults, candidate)

        # Final context dict with nested structure
        context_data = {
            **flat_context,
            "participant": participant,
            "participant_details": participant,
            "client": participant,
            "client_details": participant,
            "provider_details": provider_details,
            "coordinator": {
                "coordinator_name": coordinator_data.get("coordinator_name", ""),
                "email": coordinator_data.get("email", ""),
                "phone": coordinator_data.get("phone", ""),
            },
            "meta": meta,
            "extracted": extracted or {},
        }

        # ✅ ADD NESTED STRUCTURE FROM SCHEMA/EXTRACTED DATA
        for k, v in schema_defaults.items():
            if k not in context_data:  # don't override existing
                context_data[k] = v

        # ✅ OVERRIDE participant with extracted participant data if it exists
        if 'participant' in schema_defaults and isinstance(schema_defaults['participant'], dict):
            # Merge client data into extracted participant data
            merged_participant = {**participant}  # Start with client data
            merged_participant.update(schema_defaults['participant'])  # Override with extracted data
            context_data['participant'] = merged_participant

        # ✅ ADD FLATTENED VERSIONS FOR ALTERNATIVE PLACEHOLDER FORMATS
        # Add flattened versions with underscores (participant_name, participant_dob)
        flattened_underscore = self._flatten_dict(schema_defaults, sep='_')
        context_data.update(flattened_underscore)

        # Add flattened versions with dots (participant.name becomes participant_name for safety)
        # But keep the nested structure for proper dot notation support

        # ✅ DEBUG OUTPUT (remove this after testing)
        print("=== CONTEXT DATA BEING PASSED TO TEMPLATE ===")
        print(f"Template Type: {template_type}")
        print(f"Client ID: {client.id}")
        
        print("\n📥 RAW EXTRACTED FROM DB:")
        print(f"  Raw extracted: {extracted}")
        
        print("\n📊 PROCESSED EXTRACTED DATA:")
        if extracted:
            if 'participant' in extracted:
                print(f"  Direct participant: {extracted['participant']}")
            else:
                print("  No direct participant key found")
        else:
            print("  No extracted data found in DB")
            
        print("\n📤 FINAL CONTEXT DATA:")
        print(f"  context_data['participant']: {context_data.get('participant', 'NOT FOUND')}")
        
        print("\n🔧 FLATTENED ALTERNATIVES:")
        if 'participant_name' in context_data:
            print(f"  participant_name: '{context_data['participant_name']}'")
        if 'participant_dob' in context_data:
            print(f"  participant_dob: '{context_data['participant_dob']}'")
        print("=" * 50)

        return context_data

    def generate_docx_document(
        self, client_id: int, template_type: str,
        context: str, coordinator_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate DOCX document from template and data (sync version)"""
        try:
            # Get client data
            client = self.client_service.get_client_by_id(client_id)
            if not client:
                raise ValueError(f"Client {client_id} not found")

            # Get template info
            template = self.template_service.get_template_by_type(template_type)
            if not template:
                raise ValueError(f"Template type {template_type} not found")

            # Template file path
            template_path = self.doc_service.get_template_path(template_type)

            # Build context for docxtpl
            context_data = self._prepare_template_context(client, coordinator_data, context, template_type)

            # Output filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_name = client.full_name.replace(" ", "_")
            output_filename = f"{template_type}_{safe_name}_{timestamp}"

            # Generate DOCX
            output_path = self.doc_service.generate_docx_from_template(
                template_path, context_data, output_filename
            )

            # Save metadata to DB
            document_name = f"{template['name']} - {client.full_name}"
            content_json = {
                "context_data": context_data,  # ✅ full structured JSON for re-use
                "markdown_context": f"# {template['name']}\n\n{context}",
            }

            query = """
                INSERT INTO generated_documents
                (coordinator_id, client_id, template_id, template_type,
                document_name, content, output_path, version, credits_used, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

            doc_id = self.db.execute_insert(query, (
                coordinator_data.get("id"),
                client.id,
                template["id"],
                template_type,
                document_name,
                json.dumps(content_json, indent=2),  # ✅ pretty JSON stored
                output_path,
                1,
                10,
                "draft"
            ))

            return {
                "document_id": doc_id,
                "document_name": document_name,
                "template_type": template_type,
                "client_name": client.full_name,
                "output_path": output_path,
                "context_data": context_data,
                "content": content_json["markdown_context"],
                "generated_at": datetime.now().isoformat(),
            }

        except Exception as e:
            raise Exception(f"Document generation failed: {str(e)}")