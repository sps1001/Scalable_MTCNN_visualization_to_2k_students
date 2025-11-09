"""
SQLAlchemy Models for Attendance System
"""
from datetime import datetime
from flask_login import UserMixin
from app import db
import json

class User(UserMixin, db.Model):
    """User model for authentication"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'teacher' or 'student'
    student_name = db.Column(db.String(100), nullable=True)  # For student accounts
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_login = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    attendance_records = db.relationship('AttendanceRecord', backref='student_user', lazy='dynamic', foreign_keys='AttendanceRecord.student_id', primaryjoin='User.id==AttendanceRecord.student_id')
    marked_attendance = db.relationship('AttendanceRecord', backref='teacher_user', lazy='dynamic', foreign_keys='AttendanceRecord.marked_by_id', primaryjoin='User.id==AttendanceRecord.marked_by_id')
    corrections = db.relationship('AttendanceRecord', backref='corrector_user', lazy='dynamic', foreign_keys='AttendanceRecord.corrected_by_id', primaryjoin='User.id==AttendanceRecord.corrected_by_id')
    sessions = db.relationship('AttendanceSession', backref='teacher', lazy='dynamic', foreign_keys='AttendanceSession.teacher_id', primaryjoin='User.id==AttendanceSession.teacher_id')
    
    def __repr__(self):
        return f'<User {self.username}>'

class Student(db.Model):
    """Student model with embeddings"""
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    embeddings = db.relationship('StudentEmbedding', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    attendance_records = db.relationship('AttendanceRecord', backref='student', lazy='dynamic', foreign_keys='AttendanceRecord.student_id', primaryjoin='Student.id==AttendanceRecord.student_id')
    
    def __repr__(self):
        return f'<Student {self.name}>'
    
    def get_latest_embedding(self):
        """Get the most recent embedding for this student"""
        return self.embeddings.order_by(StudentEmbedding.created_at.desc()).first()

class StudentEmbedding(db.Model):
    """Store FaceNet embeddings for students"""
    __tablename__ = 'student_embeddings'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    embedding = db.Column(db.Text, nullable=False)  # JSON array of floats
    image_path = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    def get_embedding_array(self):
        """Convert JSON string to numpy array"""
        import numpy as np
        return np.array(json.loads(self.embedding))
    
    def set_embedding_array(self, arr):
        """Convert numpy array to JSON string"""
        import numpy as np
        if isinstance(arr, np.ndarray):
            # Convert to list and ensure all values are native Python types
            arr_list = arr.tolist()
            # Convert any remaining numpy types to native Python types
            arr_list = [float(x) if isinstance(x, (np.floating, np.float32, np.float64)) else int(x) if isinstance(x, (np.integer, np.int32, np.int64)) else x for x in arr_list]
            self.embedding = json.dumps(arr_list)
        else:
            # If it's a list, ensure all values are native Python types
            if isinstance(arr, (list, tuple)):
                arr = [float(x) if isinstance(x, (np.floating, np.float32, np.float64)) else int(x) if isinstance(x, (np.integer, np.int32, np.int64)) else x for x in arr]
            self.embedding = json.dumps(arr)
    
    def __repr__(self):
        return f'<StudentEmbedding {self.student_id}>'

class AttendanceSession(db.Model):
    """Attendance session for grouping attendance records"""
    __tablename__ = 'attendance_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    session_date = db.Column(db.Date, nullable=False, index=True)
    image_path = db.Column(db.String(500), nullable=True)  # Original group photo (deprecated, use session_images)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_submitted = db.Column(db.Boolean, default=False, nullable=False)  # Whether attendance has been finalized
    
    # Relationships
    records = db.relationship('AttendanceRecord', backref='session', lazy='dynamic', cascade='all, delete-orphan')
    detected_faces = db.relationship('DetectedFace', backref='session', lazy='dynamic', cascade='all, delete-orphan')
    session_images = db.relationship('SessionImage', backref='session', lazy='dynamic', cascade='all, delete-orphan', order_by='SessionImage.created_at')
    
    def __repr__(self):
        return f'<AttendanceSession {self.name}>'

class SessionImage(db.Model):
    """Store multiple images per session"""
    __tablename__ = 'session_images'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('attendance_sessions.id'), nullable=False, index=True)
    image_path = db.Column(db.String(500), nullable=False)  # Filename only
    annotated_image_path = db.Column(db.String(500), nullable=True)  # Filename only
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    detected_faces = db.relationship('DetectedFace', backref='session_image', lazy='dynamic', foreign_keys='DetectedFace.session_image_id')
    
    def __repr__(self):
        return f'<SessionImage {self.id}>'

class DetectedFace(db.Model):
    """Store detected faces from session images"""
    __tablename__ = 'detected_faces'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('attendance_sessions.id'), nullable=False, index=True)
    session_image_id = db.Column(db.Integer, db.ForeignKey('session_images.id'), nullable=True, index=True)  # Which image this face came from
    face_id = db.Column(db.String(100), unique=True, nullable=False, index=True)
    image_path = db.Column(db.String(500), nullable=False)  # Cropped face image
    bounding_box = db.Column(db.Text, nullable=False)  # JSON: [x, y, w, h]
    embedding = db.Column(db.Text, nullable=True)  # JSON array of floats
    predicted_student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=True)
    prediction_confidence = db.Column(db.Float, nullable=True)
    top_predictions = db.Column(db.Text, nullable=True)  # JSON: [{"name": "student", "confidence": 0.75}, ...]
    is_unknown = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    attendance_record = db.relationship('AttendanceRecord', backref='detected_face', uselist=False)
    predicted_student = db.relationship('Student', foreign_keys=[predicted_student_id])
    
    def get_bounding_box(self):
        """Get bounding box as list"""
        return json.loads(self.bounding_box)
    
    def set_bounding_box(self, bbox):
        """Set bounding box from list"""
        self.bounding_box = json.dumps(bbox)
    
    def get_embedding_array(self):
        """Get embedding as numpy array"""
        if not self.embedding:
            return None
        import numpy as np
        return np.array(json.loads(self.embedding))
    
    def set_embedding_array(self, arr):
        """Set embedding from numpy array"""
        import numpy as np
        if isinstance(arr, np.ndarray):
            # Convert to list and ensure all values are native Python types
            arr_list = arr.tolist()
            # Convert any remaining numpy types to native Python types
            arr_list = [float(x) if isinstance(x, (np.floating, np.float32, np.float64)) else int(x) if isinstance(x, (np.integer, np.int32, np.int64)) else x for x in arr_list]
            self.embedding = json.dumps(arr_list)
        else:
            # If it's a list, ensure all values are native Python types
            if isinstance(arr, (list, tuple)):
                arr = [float(x) if isinstance(x, (np.floating, np.float32, np.float64)) else int(x) if isinstance(x, (np.integer, np.int32, np.int64)) else x for x in arr]
            self.embedding = json.dumps(arr)
    
    def get_top_predictions(self):
        """Get top predictions as list of dicts"""
        if not self.top_predictions:
            return []
        return json.loads(self.top_predictions)
    
    def set_top_predictions(self, predictions):
        """Set top predictions from list of (name, confidence) tuples"""
        if predictions:
            pred_list = [{"name": str(name), "confidence": float(conf)} for name, conf in predictions]
            self.top_predictions = json.dumps(pred_list)
        else:
            self.top_predictions = None
    
    def __repr__(self):
        return f'<DetectedFace {self.face_id}>'

class AttendanceRecord(db.Model):
    """Attendance records"""
    __tablename__ = 'attendance_records'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('attendance_sessions.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    detected_face_id = db.Column(db.Integer, db.ForeignKey('detected_faces.id'), nullable=True, unique=True)
    
    # Attendance status
    status = db.Column(db.String(20), default='present', nullable=False)  # 'present' or 'absent'
    
    # Original prediction
    original_student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=True)
    original_prediction_confidence = db.Column(db.Float, nullable=True)
    
    # Who marked/corrected
    marked_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    corrected_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    
    # Timestamps
    marked_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    corrected_at = db.Column(db.DateTime, nullable=True)
    is_corrected = db.Column(db.Boolean, default=False, nullable=False)
    
    # Relationships
    original_student = db.relationship('Student', foreign_keys=[original_student_id], primaryjoin='Student.id==AttendanceRecord.original_student_id')
    
    def __repr__(self):
        return f'<AttendanceRecord {self.id}>'

class Feedback(db.Model):
    """Student feedback/messages to instructor about attendance"""
    __tablename__ = 'feedbacks'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    session_id = db.Column(db.Integer, db.ForeignKey('attendance_sessions.id'), nullable=False, index=True)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)  # 'pending', 'approved', 'rejected'
    instructor_response = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    responded_at = db.Column(db.DateTime, nullable=True)
    responded_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Relationships
    student = db.relationship('Student', backref='feedbacks')
    session = db.relationship('AttendanceSession', backref='feedbacks')
    responded_by = db.relationship('User', foreign_keys=[responded_by_id])
    
    def __repr__(self):
        return f'<Feedback {self.id}>'

