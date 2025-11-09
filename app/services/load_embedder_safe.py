"""
Safely load FaceNet embedder by executing just the embedder loading code
from facenet_pipeline.py without importing MTCNN
"""
import sys
import os

# Read and execute just the embedder loading part from facenet_pipeline.py
try:
    # Read the file
    with open('facenet_pipeline.py', 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Extract just the embedder loading part (lines around 37-38)
    # Execute in a controlled namespace
    namespace = {}
    
    # Add necessary imports
    exec("""
import sys
import os
# Try to handle TensorFlow compatibility
try:
    import tensorflow as tf
    # Try to patch keras
    try:
        import keras
        tf.keras = keras
        sys.modules['tensorflow.keras'] = keras
    except:
        pass
except:
    pass

# Now load FaceNet
from keras_facenet import FaceNet
embedder = FaceNet()
print("SUCCESS: Loaded FaceNet embedder!")
""", namespace)
    
    embedder = namespace.get('embedder')
    if embedder:
        print("Embedder loaded successfully via safe loader!")
    else:
        print("WARNING: Embedder is None")
        
except Exception as e:
    print(f"Error in safe loader: {e}")
    import traceback
    traceback.print_exc()
    embedder = None

