# backend/services/coordinator_service.py
from typing import Optional
from config.database import DatabaseManager
from backend.models.coordinator import CoordinatorProfile, CoordinatorProfileCreate
from datetime import datetime

class CoordinatorService:
    """Service for coordinator profile management with database integration"""
    
    def __init__(self):
        self.db = DatabaseManager()
    
    def create_coordinator_profile(self, profile_data: CoordinatorProfileCreate, auth_id: int) -> CoordinatorProfile:
        """
        Create (or link/update) a coordinator profile for the logged-in auth account.
        - If a profile already exists for auth_id -> update it and return it.
        - If a profile exists for the same email but with no auth_id -> attach auth_id and update.
        - If a profile exists and is linked to another auth_id -> raise (conflict).
        - Otherwise insert new profile row with auth_id.
        """
        try:
            # 1) If profile already linked to this auth_id, update it
            existing_by_auth = self.get_coordinator_by_auth_id(auth_id)
            if existing_by_auth:
                update_q = """
                    UPDATE coordinator_profiles
                    SET provider_name = ?, coordinator_name = ?, email = ?, phone = ?, profile_complete = 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """
                self.db.execute_update(update_q, (
                    profile_data.provider_name,
                    profile_data.coordinator_name,
                    profile_data.email,
                    profile_data.phone,
                    existing_by_auth.id
                ))
                return self.get_coordinator_by_id(existing_by_auth.id)

            # 2) Look for an existing profile row by email
            row = self.db.fetchone("SELECT * FROM coordinator_profiles WHERE email = ?", (profile_data.email,))
            if row:
                rowd = dict(row)

                # If DB doesn't have auth_id column yet, add it so we can link
                if "auth_id" not in rowd:
                    try:
                        self.db.execute_query("ALTER TABLE coordinator_profiles ADD COLUMN auth_id INTEGER")
                    except Exception:
                        # ignore if column already added by another thread/process
                        pass
                    # re-fetch row after altering table
                    row = self.db.fetchone("SELECT * FROM coordinator_profiles WHERE email = ?", (profile_data.email,))
                    rowd = dict(row) if row else {}

                existing_auth_id = rowd.get("auth_id")

                if existing_auth_id in (None, "", 0):
                    # attach auth_id to this existing row and update details
                    update_q = """
                        UPDATE coordinator_profiles
                        SET auth_id = ?, provider_name = ?, coordinator_name = ?, phone = ?, profile_complete = 1,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE id = ?
                    """
                    self.db.execute_update(update_q, (
                        auth_id,
                        profile_data.provider_name,
                        profile_data.coordinator_name,
                        profile_data.phone,
                        rowd["id"]
                    ))
                    return self.get_coordinator_by_id(rowd["id"])
                else:
                    # It's linked to another auth account -> do not overwrite
                    raise Exception("A coordinator profile already exists for this email and is linked to another account. If this is your account please login with that account.")

            # 3) No existing profile -> create a new row linked to auth_id
            # Ensure auth_id column exists (safe to attempt)
            try:
                # Attempt a harmless SELECT to see if auth_id exists; if not add it.
                _ = self.db.fetchone("PRAGMA table_info('coordinator_profiles')")
            except Exception:
                pass
            try:
                # Try add column if not present (ignored if exists)
                self.db.execute_query("ALTER TABLE coordinator_profiles ADD COLUMN auth_id INTEGER")
            except Exception:
                pass

            insert_q = """
                INSERT INTO coordinator_profiles
                (auth_id, provider_name, coordinator_name, email, phone, profile_complete, credits_balance, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
            coordinator_id = self.db.execute_insert(insert_q, (
                auth_id,
                profile_data.provider_name,
                profile_data.coordinator_name,
                profile_data.email,
                profile_data.phone,
                True,
                100
            ))

            return self.get_coordinator_by_id(coordinator_id)

        except Exception as e:
            raise Exception(f"Failed to create coordinator profile: {str(e)}")

    def get_coordinator_by_auth_id(self, auth_id: int) -> Optional[CoordinatorProfile]:
        """Get coordinator profile by linked auth_id"""
        try:
            query = "SELECT * FROM coordinator_profiles WHERE auth_id = ? LIMIT 1"
            result = self.db.execute_query(query, (auth_id,))
            if not result:
                return None
            row = dict(result[0])
            return CoordinatorProfile(
                id=row['id'],
                provider_name=row.get('provider_name', ''),
                coordinator_name=row.get('coordinator_name', ''),
                email=row.get('email', ''),
                phone=row.get('phone', ''),
                profile_complete=bool(row.get('profile_complete', False)),
                credits_balance=row.get('credits_balance', 0),
                created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else datetime.now(),
                updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else datetime.now()
            )
        except Exception as e:
            print(f"Error getting coordinator by auth_id: {e}")
            return None

    def get_coordinator_by_id(self, coordinator_id: int) -> Optional[CoordinatorProfile]:
        """Get coordinator by ID from database"""
        try:
            query = "SELECT * FROM coordinator_profiles WHERE id = ?"
            result = self.db.execute_query(query, (coordinator_id,))
            if not result:
                return None
            row = dict(result[0])
            return CoordinatorProfile(
                id=row['id'],
                provider_name=row.get('provider_name', ''),
                coordinator_name=row.get('coordinator_name', ''),
                email=row.get('email', ''),
                phone=row.get('phone', ''),
                profile_complete=bool(row.get('profile_complete', False)),
                credits_balance=row.get('credits_balance', 0),
                created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else datetime.now(),
                updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else datetime.now()
            )
        except Exception as e:
            print(f"Error getting coordinator by ID: {e}")
            return None

    def get_coordinator_by_email(self, email: str) -> Optional[CoordinatorProfile]:
        """Get coordinator by email from database"""
        try:
            query = "SELECT * FROM coordinator_profiles WHERE email = ? LIMIT 1"
            result = self.db.execute_query(query, (email,))
            if not result:
                return None
            row = dict(result[0])
            return CoordinatorProfile(
                id=row['id'],
                provider_name=row.get('provider_name', ''),
                coordinator_name=row.get('coordinator_name', ''),
                email=row.get('email', ''),
                phone=row.get('phone', ''),
                profile_complete=bool(row.get('profile_complete', False)),
                credits_balance=row.get('credits_balance', 0),
                created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else datetime.now(),
                updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else datetime.now()
            )
        except Exception as e:
            print(f"Error getting coordinator by email: {e}")
            return None

    def update_credits(self, coordinator_id: int, credit_change: int) -> bool:
        """Update coordinator credits (positive to add, negative to subtract)"""
        try:
            current_balance = self.get_credits_balance(coordinator_id)
            new_balance = current_balance + credit_change
            if new_balance < 0:
                raise Exception("Insufficient credits")
            query = """
                UPDATE coordinator_profiles 
                SET credits_balance = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """
            self.db.execute_update(query, (new_balance, coordinator_id))
            return True
        except Exception as e:
            print(f"Error updating credits: {e}")
            return False

    def get_credits_balance(self, coordinator_id: int) -> int:
        """Get current credits balance from database"""
        try:
            query = "SELECT credits_balance FROM coordinator_profiles WHERE id = ?"
            result = self.db.execute_query(query, (coordinator_id,))
            if result:
                return result[0]['credits_balance']
            return 0
        except Exception as e:
            print(f"Error getting credits balance: {e}")
            return 0
