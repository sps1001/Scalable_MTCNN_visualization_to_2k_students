"""
Training script for FaceNet model using data/class_dataset
This will train the model and save it for use in the web app.
"""

import os
import sys
from facenet_pipeline import train_and_save

# Configuration
DATASET_DIR = r"data\class_dataset"
MODEL_PATH = r"outputs\facenet_svm.pkl"
OUT_DIR = r"outputs"

# Training parameters
IMAGE_SIZE = (160, 160)
USE_ALIGN = True
MARGIN_RATIO = 0.20
AUGMENT_TIMES = 0  # No augmentation for now
CV_FOLDS = 5
SVM_KERNELS = ['linear', 'rbf']
C_VALUES = [0.1, 1, 10]
GAMMAS = ['scale', 1e-3]

if __name__ == "__main__":
    print("=" * 60)
    print("FaceNet Model Training for Attendance System")
    print("=" * 60)
    print(f"Dataset: {DATASET_DIR}")
    print(f"Model will be saved to: {MODEL_PATH}")
    print("=" * 60)
    
    if not os.path.exists(DATASET_DIR):
        print(f"ERROR: Dataset directory not found: {DATASET_DIR}")
        sys.exit(1)
    
    try:
        bundle = train_and_save(
            dataset_dir=DATASET_DIR,
            out_dir=OUT_DIR,
            model_path=MODEL_PATH,
            image_size=IMAGE_SIZE,
            use_align=USE_ALIGN,
            margin_ratio=MARGIN_RATIO,
            augment_times=AUGMENT_TIMES,
            cv_folds=CV_FOLDS,
            svm_kernels=SVM_KERNELS,
            c_values=C_VALUES,
            gammas=GAMMAS,
        )
        
        print("\n" + "=" * 60)
        print("Training completed successfully!")
        print(f"Model saved to: {MODEL_PATH}")
        print("=" * 60)
        
    except Exception as e:
        print(f"\nERROR during training: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

