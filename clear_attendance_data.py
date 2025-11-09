"""
Clear all attendance data from database
Keeps students and users, but clears all attendance history
"""
from app import create_app, db
from app.models import AttendanceSession, AttendanceRecord, SessionImage, DetectedFace, Feedback

def clear_attendance_data():
    """Clear all attendance-related data"""
    app = create_app()
    
    with app.app_context():
        try:
            print("="*60)
            print("Clearing Attendance Data...")
            print("="*60)
            
            # Count records before deletion
            sessions_count = AttendanceSession.query.count()
            records_count = AttendanceRecord.query.count()
            images_count = SessionImage.query.count()
            faces_count = DetectedFace.query.count()
            feedbacks_count = Feedback.query.count()
            
            print(f"\nCurrent Data:")
            print(f"  Sessions: {sessions_count}")
            print(f"  Attendance Records: {records_count}")
            print(f"  Session Images: {images_count}")
            print(f"  Detected Faces: {faces_count}")
            print(f"  Feedbacks: {feedbacks_count}")
            
            # Delete in correct order (respecting foreign keys)
            print("\nDeleting data...")
            
            # Delete feedbacks first (references sessions)
            deleted_feedbacks = Feedback.query.delete()
            print(f"  ✓ Deleted {deleted_feedbacks} feedbacks")
            
            # Delete attendance records (references sessions and students)
            deleted_records = AttendanceRecord.query.delete()
            print(f"  ✓ Deleted {deleted_records} attendance records")
            
            # Delete detected faces (references sessions)
            deleted_faces = DetectedFace.query.delete()
            print(f"  ✓ Deleted {deleted_faces} detected faces")
            
            # Delete session images (references sessions)
            deleted_images = SessionImage.query.delete()
            print(f"  ✓ Deleted {deleted_images} session images")
            
            # Delete attendance sessions
            deleted_sessions = AttendanceSession.query.delete()
            print(f"  ✓ Deleted {deleted_sessions} sessions")
            
            # Commit all deletions
            db.session.commit()
            
            print("\n" + "="*60)
            print("✓ All attendance data cleared successfully!")
            print("="*60)
            print("\nDatabase is now fresh and ready for new sessions.")
            print("Students and users are preserved.")
            print("\nYou can now start creating new sessions from scratch.")
            
        except Exception as e:
            db.session.rollback()
            print(f"\n✗ Error clearing data: {e}")
            import traceback
            traceback.print_exc()

if __name__ == '__main__':
    confirm = input("\n⚠️  WARNING: This will delete ALL attendance history!\n"
                   "   Sessions, records, images, faces, and feedbacks will be deleted.\n"
                   "   Students and users will be preserved.\n\n"
                   "   Continue? (yes/no): ")
    
    if confirm.lower() in ['yes', 'y']:
        clear_attendance_data()
    else:
        print("\nOperation cancelled.")

