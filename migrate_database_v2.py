"""
Database Migration Script v2
Adds new tables and columns for multiple images, feedback system, and attendance status
"""
from app import create_app, db
from app.models import SessionImage, Feedback
from sqlalchemy import text

def migrate_database():
    """Run database migrations"""
    app = create_app()
    
    with app.app_context():
        try:
            # Check if SessionImage table exists
            inspector = db.inspect(db.engine)
            existing_tables = inspector.get_table_names()
            
            # Add status column to attendance_records if it doesn't exist
            if 'attendance_records' in existing_tables:
                try:
                    # Check if status column exists
                    columns = [col['name'] for col in inspector.get_columns('attendance_records')]
                    if 'status' not in columns:
                        print("Adding 'status' column to attendance_records...")
                        db.session.execute(text("ALTER TABLE attendance_records ADD COLUMN status VARCHAR(20) DEFAULT 'present'"))
                        db.session.commit()
                        print("✓ Added 'status' column")
                    else:
                        print("✓ 'status' column already exists")
                except Exception as e:
                    print(f"Error adding status column: {e}")
                    db.session.rollback()
            
            # Add is_submitted column to attendance_sessions if it doesn't exist
            if 'attendance_sessions' in existing_tables:
                try:
                    columns = [col['name'] for col in inspector.get_columns('attendance_sessions')]
                    if 'is_submitted' not in columns:
                        print("Adding 'is_submitted' column to attendance_sessions...")
                        db.session.execute(text("ALTER TABLE attendance_sessions ADD COLUMN is_submitted BOOLEAN DEFAULT 0"))
                        db.session.commit()
                        print("✓ Added 'is_submitted' column")
                    else:
                        print("✓ 'is_submitted' column already exists")
                except Exception as e:
                    print(f"Error adding is_submitted column: {e}")
                    db.session.rollback()
            
            # Add session_image_id column to detected_faces if it doesn't exist
            if 'detected_faces' in existing_tables:
                try:
                    columns = [col['name'] for col in inspector.get_columns('detected_faces')]
                    if 'session_image_id' not in columns:
                        print("Adding 'session_image_id' column to detected_faces...")
                        db.session.execute(text("ALTER TABLE detected_faces ADD COLUMN session_image_id INTEGER"))
                        db.session.commit()
                        print("✓ Added 'session_image_id' column")
                    else:
                        print("✓ 'session_image_id' column already exists")
                except Exception as e:
                    print(f"Error adding session_image_id column: {e}")
                    db.session.rollback()
            
            # Create SessionImage table
            if 'session_images' not in existing_tables:
                print("Creating session_images table...")
                db.create_all()  # This will create the table based on the model
                print("✓ Created session_images table")
            else:
                print("✓ session_images table already exists")
            
            # Create Feedback table
            if 'feedbacks' not in existing_tables:
                print("Creating feedbacks table...")
                db.create_all()  # This will create the table based on the model
                print("✓ Created feedbacks table")
            else:
                print("✓ feedbacks table already exists")
            
            # Update existing attendance records to have status='present' if null
            try:
                db.session.execute(text("UPDATE attendance_records SET status='present' WHERE status IS NULL"))
                db.session.commit()
                print("✓ Updated existing attendance records with status")
            except Exception as e:
                print(f"Note: {e}")
                db.session.rollback()
            
            print("\n" + "="*60)
            print("Database migration completed successfully!")
            print("="*60)
            
        except Exception as e:
            print(f"\nError during migration: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()

if __name__ == '__main__':
    migrate_database()

