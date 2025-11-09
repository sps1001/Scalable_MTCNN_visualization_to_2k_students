"""
Main routes
"""
from flask import redirect, url_for
from flask_login import current_user
from app.main import bp

@bp.route('/')
def index():
    """Root route - redirect based on user role"""
    if current_user.is_authenticated:
        if current_user.role == 'teacher':
            return redirect(url_for('teacher.dashboard'))
        else:
            return redirect(url_for('student.dashboard'))
    return redirect(url_for('auth.login'))

