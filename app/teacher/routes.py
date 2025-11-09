"""
Teacher routes - Complete teacher portal functionality
"""
from flask import render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime, date as date_class
from functools import wraps
import os
import csv
import io
import uuid
import json
import numpy as np
from pathlib import Path

from app.teacher import bp
from app import db
from app.models import User, Student, StudentEmbedding, AttendanceSession, DetectedFace, AttendanceRecord, SessionImage, Feedback
from app.services.face_recognition import face_recognition_service
from app.services.model_service import model_service
from config import Config
from werkzeug.security import generate_password_hash

def teacher_required(f):
    """Decorator to require teacher role"""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != 'teacher':
            flash('Access denied. Teacher privileges required.', 'error')
            return redirect(url_for('student.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

@bp.route('/dashboard')
@teacher_required
def dashboard():
    """Teacher dashboard"""
    # Get statistics
    total_sessions = AttendanceSession.query.filter_by(teacher_id=current_user.id).count()
    total_students = Student.query.filter_by(is_active=True).count()
    total_records = AttendanceRecord.query.join(AttendanceSession).filter(
        AttendanceSession.teacher_id == current_user.id
    ).count()
    
    # Recent sessions
    recent_sessions = AttendanceSession.query.filter_by(
        teacher_id=current_user.id
    ).order_by(AttendanceSession.created_at.desc()).limit(5).all()
    
    return render_template('teacher/dashboard.html',
                         total_sessions=total_sessions,
                         total_students=total_students,
                         total_records=total_records,
                         recent_sessions=recent_sessions)

@bp.route('/sessions')
@teacher_required
def sessions():
    """List all attendance sessions"""
    sessions_list = AttendanceSession.query.filter_by(
        teacher_id=current_user.id
    ).order_by(AttendanceSession.session_date.desc(), AttendanceSession.created_at.desc()).all()
    
    return render_template('teacher/sessions.html', sessions=sessions_list)

@bp.route('/sessions/create', methods=['GET', 'POST'])
@teacher_required
def create_session():
    """Create a new attendance session"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        session_date = request.form.get('session_date')
        
        if not name or not session_date:
            flash('Name and date are required', 'error')
            return render_template('teacher/create_session.html')
        
        try:
            session_date = datetime.strptime(session_date, '%Y-%m-%d').date()
        except:
            flash('Invalid date format', 'error')
            return render_template('teacher/create_session.html')
        
        # Create session
        session = AttendanceSession(
            name=name,
            description=description,
            session_date=session_date,
            teacher_id=current_user.id
        )
        db.session.add(session)
        db.session.commit()
        
        flash(f'Session "{name}" created successfully', 'success')
        return redirect(url_for('teacher.upload_session_image', session_id=session.id))
    
    return render_template('teacher/create_session.html')

@bp.route('/sessions/<int:session_id>/upload', methods=['GET', 'POST'])
@teacher_required
def upload_session_image(session_id):
    """Upload multiple group photos for a session"""
    session = AttendanceSession.query.get_or_404(session_id)
    
    if session.teacher_id != current_user.id:
        flash('Access denied', 'error')
        return redirect(url_for('teacher.sessions'))
    
    if session.is_submitted:
        flash('This session has already been submitted. Cannot upload more images.', 'error')
        return redirect(url_for('teacher.session_detail', session_id=session.id))
    
    if request.method == 'POST':
        if 'files' not in request.files:
            flash('No files selected', 'error')
            return redirect(request.url)
        
        files = request.files.getlist('files')
        if not files or all(f.filename == '' for f in files):
            flash('No files selected', 'error')
            return redirect(request.url)
        
        valid_files = [f for f in files if f and f.filename and allowed_file(f.filename)]
        if not valid_files:
            flash('No valid files selected. Please upload PNG, JPG, JPEG, or GIF images.', 'error')
            return redirect(request.url)
        
        if len(valid_files) > 10:
            flash('Maximum 10 images allowed per upload. Please select fewer images.', 'error')
            return redirect(request.url)
        
        total_faces = 0
        processed_images = 0
        errors = []
        
        try:
            students_dict = {s.name: s for s in Student.query.filter_by(is_active=True).all()}
            
            for file in valid_files:
                try:
                    # Save uploaded image
                    filename = secure_filename(file.filename)
                    unique_filename = f"{uuid.uuid4().hex}_{filename}"
                    file_path = Config.UPLOAD_FOLDER / unique_filename
                    file.save(str(file_path))
                    
                    # Create SessionImage record
                    session_image = SessionImage(
                        session_id=session.id,
                        image_path=unique_filename
                    )
                    db.session.add(session_image)
                    db.session.flush()  # Get the ID
                    
                    # Process image: detect faces and predict
                    faces_data = face_recognition_service.detect_and_crop_faces(
                        file_path,
                        Config.FACES_FOLDER,
                        session_id=session.id
                    )
                    
                    if not faces_data:
                        errors.append(f'No faces detected in {filename}')
                        continue
                    
                    # Create annotated image
                    annotated_filename = f"annotated_{unique_filename}"
                    annotated_path = Config.UPLOAD_FOLDER / annotated_filename
                    face_recognition_service.create_annotated_image(
                        file_path, faces_data, annotated_path
                    )
                    session_image.annotated_image_path = annotated_filename
                    
                    # Save detected faces to database
                    for face_data in faces_data:
                        # Find student for prediction
                        predicted_student = None
                        if face_data['predicted_student']:
                            predicted_student = students_dict.get(face_data['predicted_student'])
                        
                        # Convert bbox numpy types to native Python types
                        bbox = face_data['bbox']
                        if isinstance(bbox, np.ndarray):
                            bbox = bbox.tolist()
                        elif isinstance(bbox, (list, tuple)):
                            bbox = [int(x) if isinstance(x, (np.integer, np.int32, np.int64)) else float(x) if isinstance(x, (np.floating, np.float32, np.float64)) else x for x in bbox]
                        
                        face_image_path = face_data['face_filename']
                        
                        # Create DetectedFace record
                        detected_face = DetectedFace(
                            session_id=session.id,
                            session_image_id=session_image.id,
                            face_id=face_data['face_id'],
                            image_path=face_image_path,
                            bounding_box=json.dumps(bbox),
                            predicted_student_id=predicted_student.id if predicted_student else None,
                            prediction_confidence=float(face_data['prediction_confidence']) if face_data['prediction_confidence'] is not None else None,
                            is_unknown=bool(face_data['is_unknown'])
                        )
                        
                        # Store top predictions
                        if face_data.get('top_predictions'):
                            detected_face.set_top_predictions(face_data['top_predictions'])
                        
                        if face_data['embedding'] is not None:
                            detected_face.set_embedding_array(face_data['embedding'])
                        
                        db.session.add(detected_face)
                        total_faces += 1
                    
                    processed_images += 1
                    
                except Exception as e:
                    errors.append(f'Error processing {file.filename}: {str(e)}')
                    import traceback
                    traceback.print_exc()
                    continue
            
            db.session.commit()
            
            if processed_images > 0:
                flash(f'Successfully processed {processed_images} image(s) with {total_faces} face(s) detected', 'success')
            if errors:
                flash('Some errors occurred: ' + '; '.join(errors), 'warning')
            
            return redirect(url_for('teacher.session_detail', session_id=session.id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error processing images: {str(e)}', 'error')
            import traceback
            traceback.print_exc()
            return redirect(url_for('teacher.session_detail', session_id=session.id))
    
    return render_template('teacher/upload_session.html', session=session)

@bp.route('/sessions/<int:session_id>')
@teacher_required
def session_detail(session_id):
    """View session details with detected faces from multiple images"""
    session = AttendanceSession.query.get_or_404(session_id)
    
    if session.teacher_id != current_user.id:
        flash('Access denied', 'error')
        return redirect(url_for('teacher.sessions'))
    
    # Get all session images
    session_images = SessionImage.query.filter_by(session_id=session.id).order_by(SessionImage.created_at).all()
    
    # Get detected faces grouped by image
    all_faces = DetectedFace.query.filter_by(session_id=session.id).all()
    
    # Group faces by session_image_id
    faces_by_image = {}
    for face in all_faces:
        img_id = face.session_image_id or 0  # Use 0 for faces without image_id (backward compatibility)
        if img_id not in faces_by_image:
            faces_by_image[img_id] = []
        faces_by_image[img_id].append(face)
    
    # Get all active students for dropdown
    students = Student.query.filter_by(is_active=True).order_by(Student.name).all()
    
    # If no students found, try to load from students.csv
    if not students:
        # Try to load students from CSV
        csv_file = Path('students.csv')
        if csv_file.exists():
            import csv
            with open(csv_file, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = row.get('Name', '').strip()
                    if name:
                        student = Student.query.filter_by(name=name).first()
                        if not student:
                            student = Student(name=name, is_active=True)
                            db.session.add(student)
            db.session.commit()
            # Query again
            students = Student.query.filter_by(is_active=True).order_by(Student.name).all()
    
    # Debug: Print student count
    print(f"DEBUG: Found {len(students)} students for session {session_id}")
    
    # Get attendance records for this session
    records = AttendanceRecord.query.filter_by(session_id=session.id).all()
    records_dict = {r.detected_face_id: r for r in records if r.detected_face_id}
    records_by_student = {r.student_id: r for r in records}
    
    # Get all detected student IDs (for auto-selection)
    detected_student_ids = set()
    for face in all_faces:
        if face.predicted_student_id:
            detected_student_ids.add(face.predicted_student_id)
    
    return render_template('teacher/session_detail.html',
                         session=session,
                         session_images=session_images,
                         faces_by_image=faces_by_image,
                         all_faces=all_faces,
                         students=students,
                         records=records_dict,
                         records_by_student=records_by_student,
                         detected_student_ids=detected_student_ids)

@bp.route('/sessions/<int:session_id>/mark_attendance', methods=['POST'])
@teacher_required
def mark_attendance(session_id):
    """Mark attendance for a session - marks all students absent initially, then present based on selections"""
    session = AttendanceSession.query.get_or_404(session_id)
    
    if session.teacher_id != current_user.id:
        return jsonify({'success': False, 'message': 'Access denied'})
    
    try:
        data = request.get_json()
        if not data or 'attendance' not in data:
            return jsonify({'success': False, 'message': 'No attendance data provided'})
        
        # Get all active students
        all_students = Student.query.filter_by(is_active=True).all()
        student_ids = {s.id for s in all_students}
        
        # Get all detected faces for this session
        all_faces = DetectedFace.query.filter_by(session_id=session_id).all()
        
        # Get selected student IDs from the form
        selected_student_ids = set()
        face_to_student = {}  # Map detected_face_id to student_id
        
        for face_id, student_data in data['attendance'].items():
            if isinstance(student_data, dict):
                student_id = student_data.get('student_id')
            else:
                # Backward compatibility
                student = Student.query.filter_by(name=student_data).first()
                student_id = student.id if student else None
            
            if student_id:
                selected_student_ids.add(int(student_id))
                # Find the detected face
                detected_face = DetectedFace.query.filter_by(
                    session_id=session_id,
                    face_id=face_id
                ).first()
                if detected_face:
                    face_to_student[detected_face.id] = int(student_id)
        
        # Delete existing records for this session
        AttendanceRecord.query.filter_by(session_id=session_id).delete()
        
        # Mark all students as ABSENT initially
        for student in all_students:
            record = AttendanceRecord(
                session_id=session_id,
                student_id=student.id,
                status='absent',
                marked_by_id=current_user.id
            )
            db.session.add(record)
        
        # Mark selected students as PRESENT
        for face_id, student_id in face_to_student.items():
            detected_face = DetectedFace.query.get(face_id)
            if not detected_face:
                continue
            
            # Find or create the attendance record for this student
            record = AttendanceRecord.query.filter_by(
                session_id=session_id,
                student_id=student_id
            ).first()
            
            if record:
                # Update existing record to present
                record.status = 'present'
                record.detected_face_id = face_id
                record.original_student_id = detected_face.predicted_student_id
                record.original_prediction_confidence = detected_face.prediction_confidence
            else:
                # Create new record (shouldn't happen, but just in case)
                record = AttendanceRecord(
                    session_id=session_id,
                    student_id=student_id,
                    detected_face_id=face_id,
                    status='present',
                    original_student_id=detected_face.predicted_student_id,
                    original_prediction_confidence=detected_face.prediction_confidence,
                    marked_by_id=current_user.id
                )
                db.session.add(record)
        
        # Mark session as submitted
        session.is_submitted = True
        
        db.session.commit()
        
        present_count = len(selected_student_ids)
        absent_count = len(all_students) - present_count
        
        return jsonify({
            'success': True,
            'message': f'Attendance submitted successfully! Present: {present_count}, Absent: {absent_count}',
            'present_count': present_count,
            'absent_count': absent_count
        })
    
    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@bp.route('/students')
@teacher_required
def students():
    """Manage students"""
    students_list = Student.query.order_by(Student.name).all()
    return render_template('teacher/students.html', students=students_list)

@bp.route('/students/attendance')
@teacher_required
def students_attendance():
    """View all students with attendance statistics"""
    # Get all active students
    students_list = Student.query.filter_by(is_active=True).order_by(Student.name).all()
    
    # Get all sessions
    all_sessions = AttendanceSession.query.filter_by(teacher_id=current_user.id).order_by(AttendanceSession.session_date).all()
    total_sessions = len(all_sessions)
    
    # Calculate statistics for each student
    students_stats = []
    for student in students_list:
        # Get all attendance records for this student
        records = AttendanceRecord.query.filter_by(student_id=student.id).all()
        
        # Count present and absent
        present_count = sum(1 for r in records if r.status == 'present')
        absent_count = sum(1 for r in records if r.status == 'absent')
        total_records = len(records)
        
        # Calculate percentage
        if total_sessions > 0:
            present_percentage = (present_count / total_sessions) * 100
            absent_percentage = (absent_count / total_sessions) * 100
        else:
            present_percentage = 0
            absent_percentage = 0
        
        students_stats.append({
            'student': student,
            'total_sessions': total_sessions,
            'present_count': present_count,
            'absent_count': absent_count,
            'total_records': total_records,
            'present_percentage': present_percentage,
            'absent_percentage': absent_percentage
        })
    
    return render_template('teacher/students_attendance.html',
                         students_stats=students_stats,
                         total_sessions=total_sessions)

@bp.route('/students/attendance/export')
@teacher_required
def export_students_attendance():
    """Export all students attendance statistics to CSV"""
    # Get all active students
    students_list = Student.query.filter_by(is_active=True).order_by(Student.name).all()
    
    # Get all sessions
    all_sessions = AttendanceSession.query.filter_by(teacher_id=current_user.id).order_by(AttendanceSession.session_date).all()
    total_sessions = len(all_sessions)
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(['Students Attendance Report'])
    writer.writerow(['Generated:', datetime.now().strftime('%Y-%m-%d %H:%M:%S')])
    writer.writerow(['Total Sessions:', total_sessions])
    writer.writerow([])
    writer.writerow(['Student Name', 'Total Sessions', 'Present', 'Absent', 'Present %', 'Absent %', 'Status'])
    
    # Data
    for student in students_list:
        records = AttendanceRecord.query.filter_by(student_id=student.id).all()
        present_count = sum(1 for r in records if r.status == 'present')
        absent_count = sum(1 for r in records if r.status == 'absent')
        
        if total_sessions > 0:
            present_percentage = (present_count / total_sessions) * 100
            absent_percentage = (absent_count / total_sessions) * 100
        else:
            present_percentage = 0
            absent_percentage = 0
        
        # Determine status
        if present_percentage >= 75:
            status = 'Good'
        elif present_percentage >= 50:
            status = 'Fair'
        else:
            status = 'Poor'
        
        writer.writerow([
            student.name,
            total_sessions,
            present_count,
            absent_count,
            f'{present_percentage:.1f}%',
            f'{absent_percentage:.1f}%',
            status
        ])
    
    output.seek(0)
    
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'students_attendance_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )

@bp.route('/students/create', methods=['GET', 'POST'])
@teacher_required
def create_student():
    """Create a new student and corresponding user account"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        
        if not name:
            flash('Student name is required', 'error')
            return render_template('teacher/create_student.html')
        
        # Check if student already exists
        existing = Student.query.filter_by(name=name).first()
        if existing:
            flash(f'Student "{name}" already exists', 'error')
            return render_template('teacher/create_student.html')
        
        # Create student
        student = Student(name=name)
        db.session.add(student)
        db.session.flush()  # Get the student ID
        
        # Create corresponding user account for login
        from werkzeug.security import generate_password_hash
        username = name.lower().replace(' ', '_')
        
        # Check if user already exists
        existing_user = User.query.filter_by(username=username).first()
        if not existing_user:
            user = User(
                username=username,
                password_hash=generate_password_hash('student123'),
                role='student',
                student_name=name
            )
            db.session.add(user)
            db.session.flush()
            
            # Link student to user
            student.user_id = user.id
        
        db.session.commit()
        
        flash(f'Student "{name}" created successfully with login: {username} / student123', 'success')
        return redirect(url_for('teacher.students'))
    
    return render_template('teacher/create_student.html')

@bp.route('/students/<int:student_id>/refresh_embeddings', methods=['POST'])
@teacher_required
def refresh_embeddings(student_id):
    """Refresh embeddings for a student from class_dataset"""
    student = Student.query.get_or_404(student_id)
    
    try:
        dataset_dir = Config.DATASET_DIR / student.name.lower()
        
        if not dataset_dir.exists():
            return jsonify({'success': False, 'message': f'No images found for {student.name}'})
        
        # Get all images for this student
        image_files = list(dataset_dir.glob('*.jpg')) + list(dataset_dir.glob('*.png'))
        
        if not image_files:
            return jsonify({'success': False, 'message': f'No images found for {student.name}'})
        
        embeddings_created = 0
        
        for img_path in image_files[:10]:  # Limit to 10 images
            embedding = model_service.extract_embedding(img_path)
            if embedding is not None:
                student_emb = StudentEmbedding(
                    student_id=student.id,
                    image_path=str(img_path)
                )
                student_emb.set_embedding_array(embedding)
                db.session.add(student_emb)
                embeddings_created += 1
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Created {embeddings_created} embeddings for {student.name}'
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@bp.route('/students/sync_users', methods=['POST'])
@teacher_required
def sync_student_users():
    """Create user accounts for all students that don't have one"""
    students_without_users = Student.query.filter_by(user_id=None).all()
    users_created = 0
    
    for student in students_without_users:
        username = student.name.lower().replace(' ', '_')
        
        # Check if user already exists with this username
        existing_user = User.query.filter_by(username=username).first()
        if not existing_user:
            user = User(
                username=username,
                password_hash=generate_password_hash('student123'),
                role='student',
                student_name=student.name
            )
            db.session.add(user)
            db.session.flush()
            
            # Link student to user
            student.user_id = user.id
            users_created += 1
        else:
            # Link existing user to student
            student.user_id = existing_user.id
    
    # Also create users for students that exist but don't have matching users
    all_students = Student.query.all()
    for student in all_students:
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
            db.session.flush()
            users_created += 1
        
        # Ensure student is linked to user
        if student.user_id != user.id:
            student.user_id = user.id
    
    db.session.commit()
    
    flash(f'Synced {users_created} student user account(s). All students can now login with username: [student_name] / student123', 'success')
    return redirect(url_for('teacher.students'))

@bp.route('/students/<int:student_id>/delete', methods=['POST'])
@teacher_required
def delete_student(student_id):
    """Delete a student"""
    student = Student.query.get_or_404(student_id)
    name = student.name
    
    db.session.delete(student)
    db.session.commit()
    
    flash(f'Student "{name}" deleted successfully', 'success')
    return redirect(url_for('teacher.students'))

@bp.route('/export/<int:session_id>')
@teacher_required
def export_session(session_id):
    """Export session attendance to CSV"""
    session = AttendanceSession.query.get_or_404(session_id)
    
    if session.teacher_id != current_user.id:
        flash('Access denied', 'error')
        return redirect(url_for('teacher.sessions'))
    
    # Get all records for this session - specify join explicitly to avoid ambiguity
    records = AttendanceRecord.query.filter_by(session_id=session_id).join(
        Student, AttendanceRecord.student_id == Student.id
    ).order_by(Student.name).all()
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(['Student Name', 'Status', 'Date', 'Time', 'Marked By', 'Corrected', 'Original Prediction'])
    
    # Data
    for record in records:
        writer.writerow([
            record.student.name,
            record.status.upper(),
            session.session_date.strftime('%Y-%m-%d'),
            record.marked_at.strftime('%H:%M:%S'),
            record.teacher_user.username,
            'Yes' if record.is_corrected else 'No',
            record.original_student.name if record.original_student else 'N/A'
        ])
    
    output.seek(0)
    
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'attendance_{session.name}_{session.session_date}.csv'
    )

@bp.route('/feedbacks')
@teacher_required
def feedbacks():
    """View all student feedbacks"""
    feedbacks_list = Feedback.query.join(AttendanceSession).filter(
        AttendanceSession.teacher_id == current_user.id
    ).order_by(Feedback.created_at.desc()).all()
    
    return render_template('teacher/feedbacks.html', feedbacks=feedbacks_list)

@bp.route('/feedbacks/<int:feedback_id>/respond', methods=['POST'])
@teacher_required
def respond_feedback(feedback_id):
    """Respond to student feedback and update attendance if approved"""
    feedback = Feedback.query.get_or_404(feedback_id)
    
    if feedback.session.teacher_id != current_user.id:
        return jsonify({'success': False, 'message': 'Access denied'})
    
    try:
        data = request.get_json()
        status = data.get('status')  # 'approved' or 'rejected'
        response = data.get('response', '').strip()
        update_attendance = data.get('update_attendance', False)
        
        if status not in ['approved', 'rejected']:
            return jsonify({'success': False, 'message': 'Invalid status'})
        
        feedback.status = status
        feedback.instructor_response = response
        feedback.responded_at = datetime.utcnow()
        feedback.responded_by_id = current_user.id
        
        # If approved and update_attendance is True, update the attendance record
        if status == 'approved' and update_attendance:
            # Find the attendance record for this student and session
            record = AttendanceRecord.query.filter_by(
                session_id=feedback.session_id,
                student_id=feedback.student_id
            ).first()
            
            if record:
                record.status = 'present'
                record.is_corrected = True
                record.corrected_by_id = current_user.id
                record.corrected_at = datetime.utcnow()
            else:
                # Create new record if it doesn't exist
                record = AttendanceRecord(
                    session_id=feedback.session_id,
                    student_id=feedback.student_id,
                    status='present',
                    marked_by_id=current_user.id,
                    is_corrected = True,
                    corrected_by_id=current_user.id,
                    corrected_at=datetime.utcnow()
                )
                db.session.add(record)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Feedback {status} successfully'
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@bp.route('/reports/session/<int:session_id>')
@teacher_required
def session_report(session_id):
    """Generate detailed report for a session"""
    session = AttendanceSession.query.get_or_404(session_id)
    
    if session.teacher_id != current_user.id:
        flash('Access denied', 'error')
        return redirect(url_for('teacher.sessions'))
    
    # Get all records - specify join explicitly to avoid ambiguity
    records = AttendanceRecord.query.filter_by(session_id=session_id).join(
        Student, AttendanceRecord.student_id == Student.id
    ).order_by(Student.name).all()
    
    present_count = sum(1 for r in records if r.status == 'present')
    absent_count = sum(1 for r in records if r.status == 'absent')
    total_students = len(records)
    
    # Create CSV report
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(['Session Attendance Report'])
    writer.writerow(['Session:', session.name])
    writer.writerow(['Date:', session.session_date.strftime('%Y-%m-%d')])
    writer.writerow(['Total Students:', total_students])
    writer.writerow(['Present:', present_count])
    writer.writerow(['Absent:', absent_count])
    writer.writerow([])
    writer.writerow(['Student Name', 'Status', 'Time', 'Corrected'])
    
    # Data
    for record in records:
        writer.writerow([
            record.student.name,
            record.status.upper(),
            record.marked_at.strftime('%H:%M:%S'),
            'Yes' if record.is_corrected else 'No'
        ])
    
    output.seek(0)
    
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'session_report_{session.name}_{session.session_date}.csv'
    )


