# backend/services/extraction_service.py
import os
import json
from datetime import datetime
import docx
import PyPDF2
from config.database import DatabaseManager
import google.generativeai as genai


class ExtractionService:
    """Handles document text extraction, Gemini AI JSON filling, and DB storage"""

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

    # ----------------- Load Template Schema -----------------

    def _load_template_schema(self, template_type: str) -> dict:
        """Load JSON schema for a given template_type"""

        # ✅ Map template_type → actual JSON filename
        template_map = {
            "change_of_circumstance": "change_of_circumstances.json",
            "progress_report": "progress_report.json",
            "implementation_report": "implementation_report.json",
            "support_plan": "support_plan_assessment.json",
            "support_plan_assessment": "support_plan_assessment.json",
        }

        filename = template_map.get(template_type, f"{template_type}.json")
        schema_path = os.path.join(self.templates_dir, filename)
        print("Filename", schema_path)

        if not os.path.exists(schema_path):
            raise FileNotFoundError(f"No schema found for template: {template_type} → {schema_path}")

        with open(schema_path, "r", encoding="utf-8") as f:
            return json.load(f)


    # ----------------- Gemini AI Call -----------------
    def _call_gemini(self, template_type: str, schema: dict, text: str) -> dict:
        """
        Call Gemini to fill JSON schema with extracted info.
        """
        model = genai.GenerativeModel("gemini-1.5-flash")

        prompt = f"""
        You are an information extraction assistant.

        Your job is to extract data from the given document text
        and fill the provided JSON schema with real values.

        Rules:
        - Only output raw JSON (no markdown, no explanations, no code fences).
        - Use empty strings if information is not found.
        - Do not add extra fields.
        - Always preserve the schema structure.

        Schema:
        {json.dumps(schema, indent=2)}

        Document text:
        {text[:10000]}  # allow up to 10k characters
        """

        response = model.generate_content(prompt)

        raw_output = response.text.strip()
        print("🔎 Raw Gemini Output:", raw_output[:500])  # debug preview

        # Remove markdown fences if present
        if raw_output.startswith("```"):
            raw_output = raw_output.strip("`").replace("json", "", 1).strip()

        try:
            extracted_json = json.loads(raw_output)
        except Exception as e:
            print("⚠️ JSON parsing failed:", e)
            extracted_json = schema  # fallback

        return {
            "template_type": template_type,
            "extracted": extracted_json,
            "markdown_summary": f"### Extracted {template_type}\n```json\n{json.dumps(extracted_json, indent=2)}\n```"
        }


    # ----------------- DB Storage -----------------
    def _save_to_db(self, client_id: int, template_type: str, json_data: dict):
        """Save extracted JSON + markdown + raw into database"""
        query = """
            INSERT INTO client_extracted_data
            (client_id, template_type, extracted_json, markdown_summary, raw_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        self.db.execute_insert(query, (
            client_id,
            template_type,
            json.dumps(json_data.get("extracted", {})),
            json_data.get("markdown_summary", ""),
            json.dumps(json_data),
            datetime.now().isoformat()
        ))

    # ----------------- Main API -----------------
    def extract_and_store(self, client_id: int, template_type: str, file_path: str) -> dict:
        """Extract text → load schema → call Gemini → save JSON → return structured data"""
        text = self._extract_text(file_path)
        print('Text', text)
        schema = self._load_template_schema(template_type)
        print('Schema', schema)
        extracted_json = self._call_gemini(template_type, schema, text)
        print("extracted json", extracted_json)
        self._save_to_db(client_id, template_type, extracted_json)
        return extracted_json
