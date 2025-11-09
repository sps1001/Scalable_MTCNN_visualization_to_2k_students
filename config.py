"""
Configuration settings for the Attendance System
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

class Config:
    """Base configuration"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production-12345'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or f'sqlite:///{BASE_DIR}/attendance.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # File upload settings
    UPLOAD_FOLDER = BASE_DIR / 'static' / 'uploads'
    FACES_FOLDER = BASE_DIR / 'static' / 'faces'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    
    # Model settings
    MODEL_PATH = BASE_DIR / 'outputs' / 'facenet_svm.pkl'
    DATASET_DIR = BASE_DIR / 'data' / 'class_dataset'
    
    # Face recognition settings
    FACENET_SIZE = (160, 160)
    MARGIN_RATIO = 0.20
    USE_ALIGN = True
    THRESHOLD_UNKNOWN = 0.30
    TOP_N_SUGGESTIONS = 3
    WEIGHT_SVM = 0.7
    WEIGHT_SIM = 0.3

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}

