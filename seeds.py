"""
Database seeds - Create initial data
"""
from app import create_app, db
from app.models import User, Student
from werkzeug.security import generate_password_hash
from pathlib import Path
import csv

def seed_database():
    """Seed the database with initial data"""
    app = create_app()
    
    with app.app_context():
        # Create tables first
        from app import db
        db.create_all()
        
        # Create admin user
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                password_hash=generate_password_hash('admin123'),
                role='teacher'
            )
            db.session.add(admin)
            print("Created admin user: admin / admin123")
        
        # Create students from CSV or class_dataset
        students_created = 0
        
        # Try to load from CSV
        csv_file = Path('students.csv')
        if csv_file.exists():
            with open(csv_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = row.get('Name', '').strip()
                    if name:
                        student = Student.query.filter_by(name=name).first()
                        if not student:
                            student = Student(name=name)
                            db.session.add(student)
                            students_created += 1
        else:
            # Load from class_dataset directory
            dataset_dir = Path('data/class_dataset')
            if dataset_dir.exists():
                for folder in dataset_dir.iterdir():
                    if folder.is_dir() and not folder.name.startswith('.'):
                        # Capitalize first letter of each word
                        name = ' '.join(word.capitalize() for word in folder.name.split('_'))
                        if not name:
                            name = folder.name.capitalize()
                        student = Student.query.filter_by(name=name).first()
                        if not student:
                            student = Student(name=name)
                            db.session.add(student)
                            students_created += 1
        
        # Create student user accounts
        users_created = 0
        for student in Student.query.all():
            username = student.name.lower().replace(' ', '_')
            user = User.query.filter_by(username=username).first()
            if not user:
                user = User(
                    username=username,
                    password_hash=generate_password_hash('student123'),
                    role='student',
                    student_name=student.name
                )
                db.session.add(user)
                users_created += 1
        
        db.session.commit()
        
        print(f"Seeding complete:")
        print(f"  - Students created: {students_created}")
        print(f"  - Student users created: {users_created}")
        print(f"  - Total students: {Student.query.count()}")
        print(f"  - Total users: {User.query.count()}")

if __name__ == '__main__':
    seed_database()

