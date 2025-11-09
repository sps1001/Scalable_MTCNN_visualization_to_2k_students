"""
Database migration script to add missing columns
Run this if you get errors about missing columns
"""
import sqlite3
from pathlib import Path

def migrate_database():
    """Add missing columns to database tables"""
    db_path = Path('attendance.db')
    
    if not db_path.exists():
        print("Database not found. It will be created automatically.")
        return
    
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    try:
        # Check if top_predictions column exists in detected_faces table
        cursor.execute("PRAGMA table_info(detected_faces)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'top_predictions' not in columns:
            print("Adding top_predictions column to detected_faces table...")
            cursor.execute('ALTER TABLE detected_faces ADD COLUMN top_predictions TEXT')
            conn.commit()
            print("✓ Column top_predictions added successfully")
        else:
            print("✓ Column top_predictions already exists")
        
    except Exception as e:
        print(f"Error during migration: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == '__main__':
    migrate_database()

