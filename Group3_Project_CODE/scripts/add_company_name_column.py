"""
Migration script to add missing columns to service_providers table.
This ensures the database schema matches the ServiceProvider model.
Run this if you get errors about missing columns in service_providers table.
"""
import sys
from pathlib import Path

# Add parent directory to path so we can import app
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from app.db import engine, SessionLocal


def add_missing_columns():
    """Add all missing columns to service_providers table to match the model."""
    db = SessionLocal()
    try:
        # Define all columns that should exist in service_providers table
        columns_to_add = [
            ("company_name", "VARCHAR"),
            ("description", "TEXT"),
            ("phone", "VARCHAR"),
            ("address", "TEXT"),
            ("city", "VARCHAR"),
            ("state", "VARCHAR"),
            ("country", "VARCHAR"),
            ("postal_code", "VARCHAR"),
            ("website", "VARCHAR"),
        ]
        
        print("Checking and adding missing columns to service_providers table...")
        
        for column_name, column_type in columns_to_add:
            # Check if column exists
            result = db.execute(text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name='service_providers' AND column_name=:col_name
            """), {"col_name": column_name})
            
            if result.fetchone():
                print(f"Column '{column_name}' already exists.")
            else:
                # Add the column
                print(f"Adding column '{column_name}' ({column_type})...")
                db.execute(text(f"""
                    ALTER TABLE service_providers 
                    ADD COLUMN {column_name} {column_type}
                """))
                print(f"Successfully added column '{column_name}'.")
        
        db.commit()
        print("Migration completed successfully!")
    except Exception as e:
        db.rollback()
        print(f"Error adding columns: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    add_missing_columns()

