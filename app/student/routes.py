"""
Student routes - Student portal with visual face selection for corrections
"""
from flask import render_template, request, jsonify, flash, redirect, url_for, send_file
from flask_login import login_required, current_user
from functools import wraps
from datetime import datetime, date
import io
import csv

from app.student import bp
from app import db
from app.models import User, Student, AttendanceRecord, AttendanceSession, DetectedFace, Feedback

def student_required(f):
    """Decorator to require student role"""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != 'student':
            flash('Access denied. Student privileges required.', 'error')
            return redirect(url_for('teacher.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/dashboard')
@student_required
def dashboard():
    """Student dashboard"""
    # Get student record
    student = Student.query.filter_by(name=current_user.student_name).first()
    
    if not student:
        flash('Student record not found', 'error')
        return redirect(url_for('auth.logout'))
    
    # Get all sessions
    all_sessions = AttendanceSession.query.order_by(AttendanceSession.session_date.desc()).all()
    
    # Get attendance statistics
    all_records = AttendanceRecord.query.filter_by(student_id=student.id).all()
    present_records = [r for r in all_records if r.status == 'present']
    absent_records = [r for r in all_records if r.status == 'absent']
    
    total_sessions = len(all_sessions)
    total_present = len(present_records)
    total_absent = len(absent_records)
    
    today = date.today()
    today_record = AttendanceRecord.query.filter_by(
        student_id=student.id
    ).join(AttendanceSession).filter(
        AttendanceSession.session_date == today
    ).first()
    
    # Get attendance for all sessions
    session_attendance = {}
    for session in all_sessions:
        record = AttendanceRecord.query.filter_by(
            session_id=session.id,
            student_id=student.id
        ).first()
        if record:
            session_attendance[session.id] = record.status
        else:
            session_attendance[session.id] = 'not_marked'
    
    # Recent attendance records
    recent_records = AttendanceRecord.query.filter_by(
        student_id=student.id
    ).order_by(AttendanceRecord.marked_at.desc()).limit(10).all()
    
    # Pending feedbacks
    pending_feedbacks = Feedback.query.filter_by(
        student_id=student.id,
        status='pending'
    ).count()
    
    # Create records by session dict for template
    records_by_session = {r.session_id: r for r in all_records}
    
    return render_template('student/dashboard.html',
                         student=student,
                         total_sessions=total_sessions,
                         total_present=total_present,
                         total_absent=total_absent,
                         today_record=today_record,
                         recent_records=recent_records,
                         session_attendance=session_attendance,
                         all_sessions=all_sessions,
                         records_by_session=records_by_session,
                         pending_feedbacks=pending_feedbacks)

@bp.route('/attendance')
@student_required
def attendance():
    """View all attendance records"""
    student = Student.query.filter_by(name=current_user.student_name).first()
    
    if not student:
        flash('Student record not found', 'error')
        return redirect(url_for('auth.logout'))
    
    # Get all attendance records
    records = AttendanceRecord.query.filter_by(
        student_id=student.id
    ).order_by(AttendanceRecord.marked_at.desc()).all()
    
    return render_template('student/attendance.html',
                         student=student,
                         records=records)

@bp.route('/feedback')
@student_required
def feedback():
    """View and submit feedback about attendance"""
    student = Student.query.filter_by(name=current_user.student_name).first()
    
    if not student:
        flash('Student record not found', 'error')
        return redirect(url_for('auth.logout'))
    
    # Get all sessions where student was marked absent
    absent_sessions = db.session.query(AttendanceSession).join(
        AttendanceRecord
    ).filter(
        AttendanceRecord.student_id == student.id,
        AttendanceRecord.status == 'absent'
    ).order_by(AttendanceSession.session_date.desc()).all()
    
    # Get all feedbacks from this student
    feedbacks_list = Feedback.query.filter_by(
        student_id=student.id
    ).order_by(Feedback.created_at.desc()).all()
    
    return render_template('student/feedback.html',
                         student=student,
                         absent_sessions=absent_sessions,
                         feedbacks=feedbacks_list)

@bp.route('/feedback/submit', methods=['POST'])
@student_required
def submit_feedback():
    """Submit feedback about attendance"""
    student = Student.query.filter_by(name=current_user.student_name).first()
    
    if not student:
        return jsonify({'success': False, 'message': 'Student record not found'})
    
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        message = data.get('message', '').strip()
        
        if not session_id:
            return jsonify({'success': False, 'message': 'Session ID required'})
        
        if not message:
            return jsonify({'success': False, 'message': 'Message cannot be empty'})
        
        # Verify session exists and student was marked absent
        session = AttendanceSession.query.get(session_id)
        if not session:
            return jsonify({'success': False, 'message': 'Session not found'})
        
        # Check if feedback already exists for this session
        existing = Feedback.query.filter_by(
            student_id=student.id,
            session_id=session_id
        ).first()
        
        if existing:
            return jsonify({'success': False, 'message': 'You have already submitted feedback for this session'})
        
        # Create feedback
        feedback = Feedback(
            student_id=student.id,
            session_id=session_id,
            message=message,
            status='pending'
        )
        db.session.add(feedback)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Feedback submitted successfully. The instructor will review it.'
        })
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@bp.route('/report')
@student_required
def report():
    """Generate attendance report for student"""
    student = Student.query.filter_by(name=current_user.student_name).first()
    
    if not student:
        flash('Student record not found', 'error')
        return redirect(url_for('auth.logout'))
    
    # Get all sessions
    all_sessions = AttendanceSession.query.order_by(AttendanceSession.session_date).all()
    
    # Get attendance records
    records = AttendanceRecord.query.filter_by(student_id=student.id).all()
    records_dict = {r.session_id: r for r in records}
    
    # Calculate statistics
    total_sessions = len(all_sessions)
    present_count = sum(1 for r in records if r.status == 'present')
    absent_count = sum(1 for r in records if r.status == 'absent')
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow(['Student Attendance Report'])
    writer.writerow(['Student Name:', student.name])
    writer.writerow(['Total Classes:', total_sessions])
    writer.writerow(['Present:', present_count])
    writer.writerow(['Absent:', absent_count])
    writer.writerow(['Attendance Percentage:', f'{(present_count/total_sessions*100):.1f}%' if total_sessions > 0 else '0%'])
    writer.writerow([])
    writer.writerow(['Session Name', 'Date', 'Status', 'Time'])
    
    # Data
    for session in all_sessions:
        record = records_dict.get(session.id)
        if record:
            writer.writerow([
                session.name,
                session.session_date.strftime('%Y-%m-%d'),
                record.status.upper(),
                record.marked_at.strftime('%H:%M:%S')
            ])
        else:
            writer.writerow([
                session.name,
                session.session_date.strftime('%Y-%m-%d'),
                'NOT MARKED',
                'N/A'
            ])
    
    output.seek(0)
    
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'attendance_report_{student.name}.csv'
    )

