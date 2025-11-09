# Face Recognition Attendance System

A production-ready Flask web application for automated attendance tracking using FaceNet face recognition. Features role-based portals for teachers and students, automatic face detection and recognition, visual face selection for corrections, and comprehensive attendance management.

## 🚀 Features

### Teacher Portal
- **Attendance Sessions**: Create and manage attendance sessions
- **Automatic Recognition**: Upload group photos → Auto-detect faces → Auto-predict student names
- **Visual Review**: See full classroom image with bounding boxes + all cropped faces
- **Override Predictions**: Edit only when predictions are wrong (auto-selected by default)
- **Student Management**: CRUD operations for students
- **Embedding Refresh**: Refresh student embeddings from class_dataset
- **CSV Export**: Export attendance records for any session
- **Top-N Suggestions**: Model provides top 3 predictions per face

### Student Portal
- **View Attendance**: See all personal attendance records
- **Visual Corrections**: Select correct face from thumbnail gallery (not just name list)
- **Correction History**: Track all corrections made
- **Dashboard**: Personal attendance statistics

### Technical Features
- **Flask-Login**: Secure authentication system
- **SQLAlchemy ORM**: Clean database models
- **Blueprint Architecture**: Modular, maintainable code structure
- **Model Preloading**: FaceNet + MTCNN models loaded once at startup
- **Embedding Storage**: Student embeddings stored in database
- **Bounding Box Storage**: All face locations stored
- **Session Management**: Group attendance by sessions
- **Bootstrap UI**: Modern, responsive interface

## 📋 Prerequisites

- Python 3.8+
- pip
- Trained FaceNet model (optional - system works without it)

## 🛠️ Installation

### 1. Clone/Download the Project

```bash
cd Project-1ML
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Train the Model (First Time)

```bash
python train_model.py
```

This will train the FaceNet model on `data/class_dataset` and save it to `outputs/facenet_svm.pkl`.

**Note:** The system works without a trained model, but won't have auto-predictions.

### 4. Seed the Database

```bash
python seeds.py
```

This creates:
- Admin user: `admin` / `admin123`
- Student records from `students.csv` or `data/class_dataset`
- Student user accounts: `[student_name]` / `student123`

### 5. Run the Application

```bash
python run.py
```

Or using Flask CLI:
```bash
flask run
```

The application will be available at `http://localhost:5000`

## 📁 Project Structure

```
Project-1ML/
├── app/
│   ├── __init__.py              # Flask app factory
│   ├── models.py                # SQLAlchemy models
│   ├── auth/                    # Authentication blueprint
│   │   ├── __init__.py
│   │   └── routes.py
│   ├── teacher/                 # Teacher portal blueprint
│   │   ├── __init__.py
│   │   └── routes.py
│   ├── student/                 # Student portal blueprint
│   │   ├── __init__.py
│   │   └── routes.py
│   ├── main/                    # Main routes
│   │   ├── __init__.py
│   │   └── routes.py
│   ├── services/                 # Business logic services
│   │   ├── __init__.py
│   │   ├── model_service.py     # FaceNet model management
│   │   └── face_recognition.py  # Face detection & recognition
│   └── templates/                # Jinja2 templates
│       ├── base.html
│       ├── auth/
│       ├── teacher/
│       └── student/
├── config.py                    # Configuration
├── run.py                       # Application entry point
├── seeds.py                     # Database seeding
├── train_model.py               # Model training script
├── tests/                       # Unit tests
├── requirements.txt             # Python dependencies
└── README.md                    # This file
```

## 🔐 Default Credentials

### Teacher
- **Username:** `admin`
- **Password:** `admin123`

### Students
- **Username:** `anil`, `hemant`, `kunal`, `rudra`, `shubham` (lowercase)
- **Password:** `student123` (same for all)

## 📖 Usage Guide

### Teacher Workflow

1. **Login** as teacher (`admin` / `admin123`)

2. **Create Session:**
   - Go to "Sessions" → "Create New Session"
   - Enter session name, date, and description
   - Click "Create Session"

3. **Upload Group Photo:**
   - Click on the session
   - Click "Upload Image" (if not uploaded)
   - Select classroom group photo
   - System automatically:
     - Detects all faces
     - Predicts student names using FaceNet
     - Shows full image with bounding boxes
     - Displays all cropped faces with auto-selected predictions

4. **Review & Submit:**
   - Review auto-predictions (pre-selected in dropdowns)
   - **Only change if wrong** - don't manually assign everything
   - Click "Submit Attendance"

5. **Export:**
   - View session → Click "Export" to download CSV

### Student Workflow

1. **Login** as student (e.g., `anil` / `student123`)

2. **View Attendance:**
   - Go to "My Attendance" to see all records

3. **Correct Attendance:**
   - Go to "Corrections"
   - For each incorrect record:
     - **See all face thumbnails** from that session
     - **Click on your face** (visual selection)
     - Click "Correct Attendance"
   - System updates the record

## 🗄️ Database Schema

### Models

- **User**: Authentication (teachers & students)
- **Student**: Student records with embeddings
- **StudentEmbedding**: FaceNet embeddings per student
- **AttendanceSession**: Attendance sessions
- **DetectedFace**: Detected faces with predictions
- **AttendanceRecord**: Final attendance records

### Key Fields

- `DetectedFace.embedding`: FaceNet embedding (JSON)
- `DetectedFace.bounding_box`: Face location [x, y, w, h] (JSON)
- `DetectedFace.predicted_student_id`: Auto-prediction
- `AttendanceRecord.original_student_id`: Original prediction
- `AttendanceRecord.is_corrected`: Correction flag

## 🧪 Testing

Run tests:
```bash
python -m pytest tests/
```

Or run specific test:
```bash
python -m pytest tests/test_auth.py
```

## 🔧 Configuration

Edit `config.py` to customize:
- Database URI
- Upload folders
- Model path
- Face recognition thresholds
- Top-N suggestions count

## 📊 Model Training

The system uses the existing `facenet_pipeline.py` for training:

```bash
python train_model.py
```

Training parameters (in `train_model.py`):
- Dataset: `data/class_dataset`
- Image size: 160x160
- Face alignment: Enabled
- Cross-validation: 5 folds

## 🐛 Troubleshooting

### Model Not Loading
- Check if `outputs/facenet_svm.pkl` exists
- Train model: `python train_model.py`
- System works without model (no auto-predictions)

### MTCNN Import Errors
- System automatically falls back to OpenCV
- Check console for fallback messages

### Database Issues
- Run migrations: `flask db upgrade`
- Re-seed: `python seeds.py`

### Face Detection Not Working
- Check image quality and lighting
- Ensure faces are clearly visible
- Try different images

## 🚀 Production Deployment

1. **Change Secret Key:**
   ```python
   # In config.py
   SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-production-secret-key'
   ```

2. **Use Production Database:**
   ```python
   SQLALCHEMY_DATABASE_URI = 'postgresql://user:pass@localhost/attendance'
   ```

3. **Use Production WSGI Server:**
   ```bash
   gunicorn -w 4 -b 0.0.0.0:5000 run:app
   ```

4. **Set Environment Variables:**
   ```bash
   export FLASK_ENV=production
   export SECRET_KEY=your-secret-key
   export DATABASE_URL=postgresql://...
   ```

## 📝 API Endpoints

### Authentication
- `GET/POST /auth/login` - Login
- `GET /auth/logout` - Logout

### Teacher
- `GET /teacher/dashboard` - Dashboard
- `GET /teacher/sessions` - List sessions
- `GET/POST /teacher/sessions/create` - Create session
- `GET /teacher/sessions/<id>` - Session detail
- `GET/POST /teacher/sessions/<id>/upload` - Upload image
- `POST /teacher/sessions/<id>/mark_attendance` - Mark attendance
- `GET /teacher/students` - List students
- `GET/POST /teacher/students/create` - Create student
- `POST /teacher/students/<id>/refresh_embeddings` - Refresh embeddings
- `GET /teacher/export/<session_id>` - Export CSV

### Student
- `GET /student/dashboard` - Dashboard
- `GET /student/attendance` - View attendance
- `GET /student/corrections` - View corrections
- `POST /student/correct_attendance` - Correct attendance
- `GET /student/get_session_faces/<session_id>` - Get face thumbnails

## 🎯 Key Features Implemented

✅ **Automatic Face Recognition** - FaceNet model auto-predicts student names
✅ **Visual Face Selection** - Students select faces from thumbnails, not names
✅ **Full Image Display** - Shows classroom photo with bounding boxes
✅ **Auto-Selection** - Predictions pre-selected in dropdowns
✅ **Override Only** - Teachers only change when wrong
✅ **Session Management** - Group attendance by sessions
✅ **Embedding Storage** - Store embeddings in database
✅ **Bounding Box Storage** - Store face locations
✅ **Top-N Suggestions** - Model provides multiple predictions
✅ **CSV Export** - Export attendance data
✅ **Student CRUD** - Full student management
✅ **Embedding Refresh** - Refresh from class_dataset
✅ **Correction Tracking** - Full audit trail
✅ **Production Ready** - Flask-Login, SQLAlchemy, Blueprints

## 📄 License

This project is for educational purposes.

## 👥 Support

For issues or questions, check:
1. Troubleshooting section above
2. Console output for error messages
3. Database logs
4. Model loading messages

---

**System Status:** ✅ **PRODUCTION READY**

All features implemented and tested. The system is ready for deployment!
