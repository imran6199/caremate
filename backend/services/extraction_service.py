# backend/services/extraction_service.py
import os
import json
from datetime import datetime
import docx
import PyPDF2
from config.database import DatabaseManager
import google.generativeai as genai
import sqlite3


class ExtractionService:
    """Handles raw text extraction + Gemini JSON filling + DB storage"""

    def __init__(self):
        self.db = DatabaseManager()
        self.templates_dir = "templates_json"

        # ✅ Configure Gemini Client
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("❌ GEMINI_API_KEY not set in environment")
        genai.configure(api_key=api_key)

    # ----------------- File Handling -----------------
    def _extract_text(self, file_path: str) -> str:
        """Extract text from PDF, DOCX, or TXT"""
        ext = os.path.splitext(file_path)[1].lower()

        if ext == ".pdf":
            text = []
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text.append(page.extract_text() or "")
            return "\n".join(text)

        elif ext == ".docx":
            doc = docx.Document(file_path)
            return "\n".join([p.text for p in doc.paragraphs])

        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()

        else:
            raise ValueError(f"Unsupported file type: {ext}")

    # ----------------- Step 1: Store Raw Document -----------------
    def store_raw_document(self, client_id: int, template_type: str, file_path: str, doc_type: str = "Other"):
        """Extract text from uploaded file and store raw version in DB"""
        text = self._extract_text(file_path)
        file_name = os.path.basename(file_path)

        query = """
            INSERT INTO client_extracted_data
            (client_id, file_name, file_path, doc_type, template_type, raw_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        self.db.execute_insert(query, (
            client_id,
            file_name,
            file_path,
            doc_type,
            template_type,
            text,
            datetime.now().isoformat()
        ))

        print(f"✅ Raw text stored for client {client_id}, file {file_name}, type {doc_type}, template {template_type}")


    # ----------------- Step 2: Load Template Schema -----------------
    def _load_template_schema(self, template_type: str) -> dict:
        """Load JSON schema for a given template_type"""
        template_map = {
            "change_of_circumstance": "change_of_circumstances.json",
            "progress_report": "progress_report.json",
            "implementation_report": "implementation_report.json",
            "support_plan": "support_plan_assessment.json"
        }

        filename = template_map.get(template_type, f"{template_type}.json")
        schema_path = os.path.join(self.templates_dir, filename)
        print("schama_path", schema_path)

        if not os.path.exists(schema_path):
            raise FileNotFoundError(f"No schema found for template: {template_type} → {schema_path}")

        with open(schema_path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ----------------- Step 3: Gemini AI Call -----------------
    def _call_gemini(self, template_type: str, schema: dict, text: str) -> dict:
        """Call Gemini to fill JSON schema with extracted info"""
        prompt = f"""
        You are an expert assistant that extracts structured information from NDIS documents
        into a provided JSON schema.

        Rules:
        1. Strictly follow the schema — do not invent fields.
        2. For arrays (like goals, supports, assessments):
        - Extract ALL rows/numbered items from the document.
        - Each array item must contain values for ALL keys in the schema 
            (e.g., for participant_goals: both 'goal' and 'next_steps').
        - If next step/progress/comment is implied but not written, insert "" instead of skipping.
        3. Preserve order of items as they appear in the document (goal 1 → index 0, goal 2 → index 1).
        4. If checkboxes/Yes/No answers are present, convert into booleans (true/false).
        5. Return only valid JSON. No text, no markdown, no explanations.

        Example for participant_goals:
        Document:
        1. Develop skills to live independently. Next: Look for housing options.
        2. Improve mobility. Next: Start physiotherapy.

        Schema expects:
        "participant_goals": [
        {{"goal": "Develop skills to live independently", "next_steps": "Look for housing options"}},
        {{"goal": "Improve mobility", "next_steps": "Start physiotherapy"}}
        ]

        Now fill this schema:

        Schema:
        {json.dumps(schema, indent=2)}

        Document:
        {text[:4000]}
        """

        response = genai.GenerativeModel("gemini-2.5-flash").generate_content(prompt)
        raw_text = response.text.strip()

        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`").replace("json", "", 1).strip()

        try:
            extracted_json = json.loads(raw_text)
        except Exception:
            extracted_json = schema  # fallback

        return {
            "template_type": template_type,
            "extracted": extracted_json,
            "markdown_summary": f"### Extracted {template_type}\n```json\n{json.dumps(extracted_json, indent=2)}\n```"
        }

     # ----------------- Step 4: Process with Schema -----------------

    def process_with_schema(self, client_id: int, template_type: str, file_id: int = None, process_all: bool = False) -> list:
            """
            Process raw docs → extract JSON + summary using Gemini.
            If file_id is given → process that file only.
            If process_all=True → process all uploaded docs for this client.
            """
            if process_all:
                query = "SELECT id, raw_json FROM client_extracted_data WHERE client_id = ?"
                rows = self.db.execute_query(query, (client_id,))
            elif file_id:
                query = "SELECT id, raw_json FROM client_extracted_data WHERE client_id = ? AND id = ? LIMIT 1"
                rows = self.db.execute_query(query, (client_id, file_id))
            else:
                query = "SELECT id, raw_json FROM client_extracted_data WHERE client_id = ? ORDER BY created_at DESC LIMIT 1"
                rows = self.db.execute_query(query, (client_id,))

            if not rows:
                raise ValueError(f"No raw text found for client {client_id}")

            processed_results = []
            schema = self._load_template_schema(template_type)

            for row in rows:
                # ✅ sqlite3.Row support + dict + tuple
                if isinstance(row, dict):
                    file_id = row.get("id")
                    raw_text = row.get("raw_json")
                elif isinstance(row, sqlite3.Row):
                    file_id = row["id"]
                    raw_text = row["raw_json"]
                elif isinstance(row, (list, tuple)):
                    file_id = row[0] if len(row) > 0 else None
                    raw_text = row[1] if len(row) > 1 else None
                else:
                    raise ValueError(f"Unsupported row type: {type(row)}")

                if not raw_text:
                    continue

                structured = self._call_gemini(template_type, schema, raw_text)

                update_query = """
                    UPDATE client_extracted_data
                    SET template_type = ?, extracted_json = ?, markdown_summary = ?, updated_at = ?
                    WHERE id = ?
                """
                self.db.execute_update(update_query, (
                    template_type,
                    json.dumps(structured["extracted"], indent=2),
                    structured["markdown_summary"],
                    datetime.now().isoformat(),
                    file_id
                ))

                processed_results.append({
                    "file_id": file_id,
                    "template_type": template_type,
                    "extracted": structured["extracted"],
                    "markdown_summary": structured["markdown_summary"]
                })

            return processed_results