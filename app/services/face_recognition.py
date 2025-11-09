"""
Face Recognition Service - Handles face detection and recognition
"""
import os
import cv2
import numpy as np
import uuid
from pathlib import Path
from app.services.model_service import model_service, detect_and_align, FACENET_SIZE_DEFAULT, ALIGN_DEFAULT, MARGIN_RATIO_DEFAULT

class FaceRecognitionService:
    """Service for face detection and recognition"""
    
    def __init__(self):
        self.model_service = model_service
    
    def detect_and_crop_faces(self, image_path, output_dir, session_id=None):
        """
        Detect faces in an image, crop them, and return face data.
        Returns list of dicts with face information.
        """
        os.makedirs(output_dir, exist_ok=True)
        
        # Load image
        bgr = cv2.imread(str(image_path))
        if bgr is None:
            raise ValueError(f"Could not load image: {image_path}")
        
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h_img, w_img = rgb.shape[:2]
        
        # Get model config
        image_size = tuple(model_service.config.get("image_size", FACENET_SIZE_DEFAULT))
        use_align = bool(model_service.config.get("use_align", ALIGN_DEFAULT))
        margin_ratio = float(model_service.config.get("margin_ratio", MARGIN_RATIO_DEFAULT))
        
        # Detect and align faces
        crops = detect_and_align(rgb, image_size, use_align, margin_ratio)
        
        if not crops:
            return []
        
        face_data = []
        base_name = Path(image_path).stem
        
        for i, (crop_rgb, (x, y, w, h)) in enumerate(crops):
            # Generate unique face ID
            face_id = f"{base_name}_face_{i}_{uuid.uuid4().hex[:8]}"
            if session_id:
                face_id = f"session_{session_id}_{face_id}"
            
            # Save cropped face
            face_filename = f"{face_id}.jpg"
            face_path = os.path.join(output_dir, face_filename)
            
            # Convert back to BGR for saving
            crop_bgr = cv2.cvtColor(crop_rgb, cv2.COLOR_BGR2RGB)
            cv2.imwrite(str(face_path), crop_bgr)
            
            # Extract embedding
            embedding = model_service.extract_embedding(face_path)
            
            # Predict student name - ensure model is loaded
            student_name = None
            confidence = 0.0
            is_unknown = True
            
            if model_service.model_loaded and model_service.embedder:
                student_name, confidence, is_unknown = model_service.get_best_prediction(face_path)
                print(f"Predicted: {student_name}, confidence: {confidence}, unknown: {is_unknown}")
            else:
                print(f"WARNING: Model not loaded or embedder not available. Model loaded: {model_service.model_loaded}, Embedder: {model_service.embedder is not None}")
            
            # Get top N suggestions
            top_predictions = []
            if model_service.model_loaded and model_service.embedder:
                try:
                    top_predictions = model_service.predict_face(face_path, top_n=3)
                    print(f"Top predictions for {face_id}: {top_predictions}")
                except Exception as e:
                    print(f"Error getting top predictions: {e}")
                    import traceback
                    traceback.print_exc()
            
            # Convert bbox to native Python types (not numpy int32)
            bbox = [int(x) for x in [x, y, w, h]]
            
            face_data.append({
                'face_id': face_id,
                'face_path': str(face_path),
                'face_filename': face_filename,
                'bbox': bbox,
                'embedding': embedding,
                'predicted_student': student_name if not is_unknown and student_name else None,
                'prediction_confidence': float(confidence) if confidence is not None else None,
                'is_unknown': is_unknown or not student_name,
                'top_predictions': top_predictions  # List of (name, confidence) tuples
            })
        
        return face_data
    
    def create_annotated_image(self, image_path, faces_data, output_path):
        """
        Create annotated image with bounding boxes and labels
        """
        bgr = cv2.imread(str(image_path))
        if bgr is None:
            return False
        
        for face in faces_data:
            x, y, w, h = face['bbox']
            student_name = face.get('predicted_student', 'Unknown')
            confidence = face.get('prediction_confidence', 0.0)
            is_unknown = face.get('is_unknown', True)
            
            # Choose color based on prediction
            color = (0, 0, 255) if is_unknown else (0, 255, 0)
            
            # Draw bounding box
            cv2.rectangle(bgr, (x, y), (x + w, y + h), color, 2)
            
            # Draw label
            label = f"{student_name} ({confidence*100:.1f}%)" if not is_unknown else "Unknown"
            cv2.putText(bgr, label, (x, max(15, y - 8)),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        cv2.imwrite(str(output_path), bgr)
        return True

# Global instance
face_recognition_service = FaceRecognitionService()

