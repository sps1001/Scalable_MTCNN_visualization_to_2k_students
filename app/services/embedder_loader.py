"""
Load FaceNet embedder with TensorFlow compatibility fixes
This module loads the embedder before MTCNN is imported
"""
import os
import sys

# Fix TensorFlow 2.16+ compatibility BEFORE importing keras_facenet
try:
    import tensorflow as tf
    try:
        version = tf.__version__
        print(f"TensorFlow version: {version}")
    except:
        print("TensorFlow loaded (version check failed)")
    
    # For TensorFlow 2.16+, keras is separate - try to import it
    try:
        import keras
        # Make tensorflow.keras point to keras
        tf.keras = keras
        sys.modules['tensorflow.keras'] = keras
        # Also patch submodules
        sys.modules['tensorflow.keras.models'] = keras.models
        sys.modules['tensorflow.keras.layers'] = keras.layers
        sys.modules['tensorflow.keras.backend'] = keras.backend
        
        # Fix missing functions in keras.backend - patch if needed
        import numpy as np
        
        if not hasattr(keras.backend, 'int_shape'):
            # Add int_shape to keras.backend if missing
            def int_shape(x):
                if hasattr(x, 'shape'):
                    return x.shape
                elif hasattr(x, 'get_shape'):
                    return tuple(x.get_shape().as_list())
                else:
                    return None
            keras.backend.int_shape = int_shape
            print("Patched keras.backend.int_shape")
        
        if not hasattr(keras.backend, 'l2_normalize'):
            # Add l2_normalize to keras.backend if missing - use TensorFlow's version
            try:
                import tensorflow as tf
                # Use TensorFlow's l2_normalize
                def l2_normalize(x, axis=None):
                    """L2 normalize using TensorFlow"""
                    return tf.nn.l2_normalize(x, axis=axis if axis is not None else 1)
                keras.backend.l2_normalize = l2_normalize
                print("Patched keras.backend.l2_normalize using TensorFlow")
            except Exception as e:
                print(f"Could not patch l2_normalize: {e}")
                # Fallback to numpy-based implementation
                def l2_normalize(x, axis=None):
                    """L2 normalize a tensor (numpy fallback)"""
                    if hasattr(x, 'numpy'):
                        x_np = x.numpy()
                    elif hasattr(x, '__array__'):
                        x_np = np.array(x)
                    else:
                        x_np = x
                    
                    # Calculate L2 norm
                    norm = np.linalg.norm(x_np, axis=axis if axis is not None else 1, keepdims=True)
                    norm = np.where(norm == 0, 1, norm)  # Avoid division by zero
                    
                    # Normalize
                    normalized = x_np / norm
                    
                    # Return as tensor if original was tensor
                    if hasattr(x, 'numpy'):
                        import tensorflow as tf
                        return tf.constant(normalized)
                    return normalized
                
                keras.backend.l2_normalize = l2_normalize
                print("Patched keras.backend.l2_normalize using numpy fallback")
        
        print("Using standalone keras package - patched tensorflow.keras")
    except ImportError as ke:
        print(f"Could not import standalone keras: {ke}")
        # Try to patch tensorflow.keras
        if not hasattr(tf, 'keras'):
            try:
                # Try different paths
                import importlib
                # Try tensorflow._api.v2.keras
                try:
                    keras_module = importlib.import_module('tensorflow._api.v2.keras')
                    tf.keras = keras_module
                    sys.modules['tensorflow.keras'] = keras_module
                    print("Patched tensorflow.keras via _api.v2")
                except:
                    # Try tensorflow.python.keras
                    try:
                        keras_module = importlib.import_module('tensorflow.python.keras')
                        tf.keras = keras_module
                        sys.modules['tensorflow.keras'] = keras_module
                        print("Patched tensorflow.keras via python.keras")
                    except:
                        pass
            except Exception as e:
                print(f"Could not patch tensorflow.keras: {e}")
except Exception as e:
    print(f"TensorFlow import error: {e}")

# Now try to load FaceNet
embedder = None
try:
    from keras_facenet import FaceNet
    embedder = FaceNet()
    print("SUCCESS: FaceNet embedder loaded!")
except Exception as e:
    print(f"ERROR: Could not load FaceNet embedder: {e}")
    import traceback
    traceback.print_exc()
    embedder = None

