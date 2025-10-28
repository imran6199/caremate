# backend/services/auth_service.py
import bcrypt
from config.database import DatabaseManager

class AuthService:
    def __init__(self):
        self.db = DatabaseManager()

    def create_user(self, email: str, password: str):
        """Create auth user only - NO auto profile creation"""
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
        query = "INSERT INTO coordinator_auth (email, password_hash) VALUES (?, ?)"
        try:
            user_id = self.db.execute_insert(query, (email, hashed))
            return user_id
        except Exception as e:
            raise Exception(f"Signup failed: {str(e)}")

    def authenticate_user(self, email: str, password: str):
        """Authenticate user credentials"""
        query = "SELECT * FROM coordinator_auth WHERE email = ?"
        row = self.db.fetchone(query, (email,))
        if not row:
            return None
        if bcrypt.checkpw(password.encode("utf-8"), row["password_hash"]):
            return row
        return None