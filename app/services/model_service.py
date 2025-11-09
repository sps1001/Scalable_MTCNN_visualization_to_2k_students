"""
Model Service - Preloads and manages FaceNet + MTCNN models
"""
import os
import cv2
import numpy as np
import joblib
from pathlib import Path
from numpy.linalg import norm
from sklearn.preprocessing import Normalizer
from sklearn.pipeline import Pipeline

# Try to import from facenet_pipeline, fallback if MTCNN fails
embedder = None
detector = None
detect_and_align = None
cosine_similarity = None
FACENET_SIZE_DEFAULT = (160, 160)
ALIGN_DEFAULT = True
MARGIN_RATIO_DEFAULT = 0.20
MTCNN_AVAILABLE = False

# Try to import embedder using dedicated loader (handles TensorFlow compatibility)
embedder = None
detector = None

# Try multiple methods to load embedder
embedder = None

# Method 1: Try embedder_loader
try:
    from app.services.embedder_loader import embedder as loaded_embedder
    embedder = loaded_embedder
    if embedder is not None:
        print("Successfully loaded FaceNet embedder via embedder_loader!")
except Exception as e:
    print(f"Method 1 failed: {e}")
    
    # Method 2: Try safe loader (executes code directly)
    try:
        from app.services.load_embedder_safe import embedder as safe_embedder
        embedder = safe_embedder
        if embedder is not None:
            print("Successfully loaded FaceNet embedder via safe loader!")
    except Exception as e2:
        print(f"Method 2 failed: {e2}")
        
        # Method 3: Try direct import with keras patch
        try:
            import tensorflow as tf
            try:
                import keras
                tf.keras = keras
                sys.modules['tensorflow.keras'] = keras
            except:
                pass
            from keras_facenet import FaceNet
            embedder = FaceNet()
            print("Successfully loaded FaceNet embedder directly!")
        except Exception as e3:
            print(f"Method 3 failed: {e3}")
            embedder = None

# Try to import other functions from facenet_pipeline (may fail due to MTCNN)
try:
    import facenet_pipeline
    detector = getattr(facenet_pipeline, 'detector', None)
    detect_and_align = facenet_pipeline.detect_and_align
    cosine_similarity = facenet_pipeline.cosine_similarity
    FACENET_SIZE_DEFAULT = facenet_pipeline.FACENET_SIZE_DEFAULT
    ALIGN_DEFAULT = facenet_pipeline.ALIGN_DEFAULT
    MARGIN_RATIO_DEFAULT = facenet_pipeline.MARGIN_RATIO_DEFAULT
    if detector is not None:
        MTCNN_AVAILABLE = True
    else:
        MTCNN_AVAILABLE = False
except (ImportError, AttributeError) as e:
    print(f"Warning: Could not import MTCNN from facenet_pipeline ({e}). Using OpenCV fallback.")
    MTCNN_AVAILABLE = False
    detector = None
    # Set defaults
    FACENET_SIZE_DEFAULT = (160, 160)
    ALIGN_DEFAULT = True
    MARGIN_RATIO_DEFAULT = 0.20

# Create dummy functions for fallback (if not already defined)
if 'cosine_similarity' not in globals() or cosine_similarity is None:
    def cosine_similarity(a, b):
        denom = (norm(a) * norm(b))
        if denom == 0:
            return 0.0
        return float(np.dot(a, b) / denom)

if 'detect_and_align' not in globals() or detect_and_align is None:
    def detect_and_align(rgb_img, image_size, use_align, margin_ratio):
        # Fallback to OpenCV
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        gray = cv2.cvtColor(rgb_img, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        crops = []
        for (x, y, w, h) in faces:
            m = int(margin_ratio * max(w, h))
            xa, ya = max(0, x - m), max(0, y - m)
            xb, yb = min(rgb_img.shape[1], x + w + m), min(rgb_img.shape[0], y + h + m)
            crop = rgb_img[ya:yb, xa:xb]
            if crop.size == 0:
                continue
            crop = cv2.resize(crop, image_size)
            crops.append((crop, (x, y, w, h)))
        return crops

class ModelService:
    """Singleton service for managing FaceNet model"""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.model_loaded = False
            self.pipeline = None
            self.persons = None
            self.class_means = None
            self.normalizer = None
            self.config = {}
            # Use embedder from facenet_pipeline (already loaded there)
            self.embedder = embedder if embedder is not None else None
            self.detector = detector if MTCNN_AVAILABLE and detector is not None else None
            self._initialized = True
            
            # Debug: Check embedder status
            if self.embedder is None:
                print("WARNING: FaceNet embedder is None. Attempting to load...")
                try:
                    # Try to import from embedder_loader (which has compatibility fixes)
                    try:
                        from app.services.embedder_loader import embedder as loaded_embedder
                        if loaded_embedder is not None:
                            self.embedder = loaded_embedder
                            print("Successfully loaded FaceNet embedder from embedder_loader!")
                        else:
                            raise ImportError("Embedder from embedder_loader is None")
                    except Exception as e1:
                        print(f"Could not load from embedder_loader: {e1}")
                        # Try direct import as fallback
                        try:
                            import tensorflow.python.keras as keras
                        except:
                            try:
                                import tensorflow.keras as keras
                            except:
                                pass
                        
                        from keras_facenet import FaceNet
                        self.embedder = FaceNet()
                        print("Successfully loaded FaceNet embedder directly!")
                except Exception as e:
                    print(f"Could not load embedder: {e}")
                    print("NOTE: Without embedder, predictions will show 'Unknown'.")
                    print("The embedder from facenet_pipeline.py should be used.")
            else:
                print("FaceNet embedder loaded from facenet_pipeline!")
    
    def load_model(self, model_path):
        """Load the trained FaceNet model"""
        if self.model_loaded:
            return True
        
        if not os.path.exists(model_path):
            print(f"WARNING: Model not found at {model_path}")
            return False
        
        try:
            bundle = joblib.load(model_path)
            
            if "pipeline" in bundle:
                self.pipeline = bundle["pipeline"]
                self.persons = bundle["persons"]
                self.class_means = bundle["class_means"]
                self.config = bundle.get("config", {})
                self.normalizer = self.pipeline.named_steps['normalizer']
            else:
                # Old format compatibility
                clf = bundle["clf"]
                in_encoder = bundle["in_encoder"]
                out_encoder = bundle["out_encoder"]
                self.persons = bundle["persons"]
                
                self.pipeline = Pipeline([
                    ("normalizer", in_encoder),
                    ("svc", clf)
                ])
                self.normalizer = in_encoder
                self.class_means = None
                self.config = {
                    "image_size": FACENET_SIZE_DEFAULT,
                    "use_align": ALIGN_DEFAULT,
                    "margin_ratio": MARGIN_RATIO_DEFAULT,
                }
            
            self.model_loaded = True
            print(f"Model loaded successfully. Recognizing {len(self.persons)} students.")
            return True
            
        except Exception as e:
            print(f"Error loading model: {e}")
            return False
    
    def predict_face(self, face_image_path, top_n=3):
        """
        Predict student name(s) from a face image.
        Returns: List of (student_name, confidence) tuples, sorted by confidence
        """
        if not self.model_loaded or not self.embedder:
            return []
        
        try:
            # Load and preprocess face image
            bgr = cv2.imread(str(face_image_path))
            if bgr is None:
                return []
            
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            
            # Resize to model input size
            image_size = tuple(self.config.get("image_size", FACENET_SIZE_DEFAULT))
            if rgb.shape[:2] != image_size:
                rgb = cv2.resize(rgb, image_size)
            
            # Extract embedding
            emb_raw = self.embedder.embeddings([rgb])[0].astype("float32")
            
            # Predict
            proba = self.pipeline.predict_proba([emb_raw])[0]
            
            # Get top N predictions
            top_indices = np.argsort(proba)[-top_n:][::-1]
            
            predictions = []
            for idx in top_indices:
                student_name = self.persons[idx]
                prob = float(proba[idx])
                
                # Calculate combined confidence
                if self.class_means is not None:
                    emb_n = self.normalizer.transform([emb_raw])[0]
                    sim = cosine_similarity(emb_n, self.class_means[idx])
                    total_w = max(1e-9, (0.7 + 0.3))
                    combined = (0.7 * prob + 0.3 * sim) / total_w
                    combined = max(0.0, min(1.0, combined))
                else:
                    combined = prob
                
                predictions.append((student_name, combined))
            
            return predictions
                
        except Exception as e:
            print(f"Error predicting face: {e}")
            return []
    
    def get_best_prediction(self, face_image_path, threshold=0.30):
        """Get the best prediction for a face"""
        predictions = self.predict_face(face_image_path, top_n=1)
        if not predictions:
            return None, 0.0, True
        
        student_name, confidence = predictions[0]
        is_unknown = confidence < threshold
        
        return student_name, confidence, is_unknown
    
    def extract_embedding(self, face_image_path):
        """Extract FaceNet embedding from a face image"""
        if not self.embedder:
            return None
        try:
            bgr = cv2.imread(str(face_image_path))
            if bgr is None:
                return None
            
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            image_size = tuple(self.config.get("image_size", FACENET_SIZE_DEFAULT))
            
            if rgb.shape[:2] != image_size:
                rgb = cv2.resize(rgb, image_size)
            
            embedding = self.embedder.embeddings([rgb])[0].astype("float32")
            return embedding
            
        except Exception as e:
            print(f"Error extracting embedding: {e}")
            return None

# Global instance
model_service = ModelService()

