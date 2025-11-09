"""
Run script for the Attendance System
"""
from app import create_app, db
from app.models import User, Student
from app.services.model_service import model_service
from config import Config
from werkzeug.security import generate_password_hash
from pathlib import Path
import csv

app = create_app()

@app.before_request
def initialize():
    """Initialize database and load model on first request"""
    if not hasattr(app, 'initialized'):
        with app.app_context():
            # Create tables
            db.create_all()
            
            # Create default admin if not exists
            admin = User.query.filter_by(username='admin').first()
            if not admin:
                admin = User(
                    username='admin',
                    password_hash=generate_password_hash('admin123'),
                    role='teacher'
                )
                db.session.add(admin)
                db.session.commit()
                print("Created default admin user: admin / admin123")
            
            # Load students from students.csv if it exists
            csv_file = Path('students.csv')
            if csv_file.exists():
                students_created = 0
                users_created = 0
                with open(csv_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        name = row.get('Name', '').strip()
                        if name:
                            # Create student if doesn't exist
                            student = Student.query.filter_by(name=name).first()
                            if not student:
                                student = Student(name=name, is_active=True)
                                db.session.add(student)
                                students_created += 1
                            
                            # Create user account if doesn't exist
                            username = name.lower().replace(' ', '_')
                            user = User.query.filter_by(username=username).first()
                            if not user:
                                user = User(
                                    username=username,
                                    password_hash=generate_password_hash('student123'),
                                    role='student',
                                    student_name=name
                                )
                                db.session.add(user)
                                db.session.flush()
                                users_created += 1
                            
                            # Link student to user
                            if student.user_id != user.id:
                                student.user_id = user.id
                
                if students_created > 0 or users_created > 0:
                    db.session.commit()
                    if students_created > 0:
                        print(f"Created {students_created} student(s) from students.csv")
                    if users_created > 0:
                        print(f"Created {users_created} student user account(s)")
            
            # Load FaceNet model
            if Config.MODEL_PATH.exists():
                print("Loading FaceNet model...")
                if model_service.load_model(str(Config.MODEL_PATH)):
                    print(f"Model loaded! Recognizing: {list(model_service.persons)}")
                else:
                    print("WARNING: Model file exists but failed to load!")
            else:
                print(f"WARNING: Model not found at {Config.MODEL_PATH}")
                print("Train the model first: python train_model.py")
                print("The system will work but without auto-predictions.")
        
        app.initialized = True

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        # Create default admin
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                password_hash=generate_password_hash('admin123'),
                role='teacher'
            )
            db.session.add(admin)
            db.session.commit()
            print("Created default admin user: admin / admin123")
        
        # Load students from students.csv
        csv_file = Path('students.csv')
        if csv_file.exists():
            students_created = 0
            users_created = 0
            with open(csv_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = row.get('Name', '').strip()
                    if name:
                        # Create student if doesn't exist
                        student = Student.query.filter_by(name=name).first()
                        if not student:
                            student = Student(name=name, is_active=True)
                            db.session.add(student)
                            students_created += 1
                        
                        # Create user account if doesn't exist
                        username = name.lower().replace(' ', '_')
                        user = User.query.filter_by(username=username).first()
                        if not user:
                            user = User(
                                username=username,
                                password_hash=generate_password_hash('student123'),
                                role='student',
                                student_name=name
                            )
                            db.session.add(user)
                            db.session.flush()
                            users_created += 1
                        
                        # Link student to user
                        if student.user_id != user.id:
                            student.user_id = user.id
            
            if students_created > 0 or users_created > 0:
                db.session.commit()
                if students_created > 0:
                    print(f"Created {students_created} student(s) from students.csv")
                if users_created > 0:
                    print(f"Created {users_created} student user account(s)")
        
        # Load model
        if Config.MODEL_PATH.exists():
            print("Loading FaceNet model...")
            model_service.load_model(str(Config.MODEL_PATH))
            print("Model loaded successfully!")
        else:
            print(f"WARNING: Model not found at {Config.MODEL_PATH}")
            print("Train the model first: python train_model.py")
            print("The system will work but without auto-predictions.")
    
    print("\n" + "="*60)
    print("Attendance System Starting...")
    print("="*60)
    print("Access at: http://localhost:5000")
    print("Teacher: admin / admin123")
    print("Student: [student_name] / student123")
    print("="*60 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)

