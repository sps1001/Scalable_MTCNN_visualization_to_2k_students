import os
import cv2
import glob
import joblib
import random
import numpy as np
from pathlib import Path
from numpy.linalg import norm
from sklearn.svm import SVC
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
from sklearn.preprocessing import LabelEncoder, Normalizer
from mtcnn import MTCNN
from keras_facenet import FaceNet
from docx import Document
from docx.shared import Inches
import argparse

# -----------------------------
# CONFIG (defaults; overridable via CLI)
# -----------------------------
DATASET_DIR_DEFAULT   = r"data\class_dataset"               # one subfolder per identity
TEST_DIR_DEFAULT      = r"C:\Users\Dell\Desktop\Project-1ML/test_images"                # images to run after training (multi-face OK)
OUT_DIR_DEFAULT       = r"outputs"                    # annotated images + doc
MODEL_PATH_DEFAULT    = r"outputs\facenet_svm.pkl"

FACENET_SIZE_DEFAULT  = (160, 160)
UNKNOWN_THRESHOLD_DEF = 0.30                          # 30%: draw red if below this or unknown
MARGIN_RATIO_DEFAULT  = 0.20
ALIGN_DEFAULT         = True
AUGMENT_DEFAULT       = 0

# -----------------------------
# INIT MODELS
# -----------------------------
print("Loading FaceNet + MTCNN …")
embedder = FaceNet()   # 512-d embeddings
detector = MTCNN()

# -----------------------------
# UTILS
# -----------------------------
def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = (norm(a) * norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)

def _apply_basic_augmentations(img_rgb: np.ndarray) -> np.ndarray:
    """Apply one random light augmentation for robustness."""
    choice = random.choice(["flip", "bright", "blur", "jpeg", "none"])
    out = img_rgb.copy()
    if choice == "flip":
        out = cv2.flip(out, 1)
    elif choice == "bright":
        alpha = np.random.uniform(0.85, 1.15)
        beta = int(np.random.uniform(-20, 20))
        out = cv2.convertScaleAbs(out, alpha=alpha, beta=beta)
    elif choice == "blur":
        k = int(np.random.choice([3, 5]))
        out = cv2.GaussianBlur(out, (k, k), 0)
    elif choice == "jpeg":
        q = int(np.random.uniform(60, 90))
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), q]
        _, enc = cv2.imencode('.jpg', cv2.cvtColor(out, cv2.COLOR_RGB2BGR), encode_param)
        out = cv2.cvtColor(cv2.imdecode(enc, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    return out

def _align_by_keypoints_full(rgb_img: np.ndarray, keypoints: dict, output_size: tuple[int, int]) -> np.ndarray:
    """Align face to a canonical pose using eye and mouth keypoints."""
    w, h = output_size
    src = np.float32([
        keypoints.get('left_eye'),
        keypoints.get('right_eye'),
        keypoints.get('mouth_right')
    ])
    dst = np.float32([
        (0.35 * w, 0.35 * h),
        (0.65 * w, 0.35 * h),
        (0.60 * w, 0.75 * h)
    ])
    M = cv2.getAffineTransform(src, dst)
    aligned = cv2.warpAffine(rgb_img, M, (w, h), flags=cv2.INTER_LINEAR)
    return aligned

def detect_and_align(rgb_img: np.ndarray, image_size: tuple[int, int], use_align: bool, margin_ratio: float):
    """Return list of (crop_rgb, (x1,y1,w,h)) for each detected face.
    If use_align, perform landmark alignment to image_size.
    Otherwise, expand bbox with margin_ratio and resize to image_size.
    """
    faces = detector.detect_faces(rgb_img)
    crops = []
    h_img, w_img = rgb_img.shape[:2]
    for f in faces:
        x1, y1, w, h = f['box']
        x1, y1 = abs(int(x1)), abs(int(y1))
        x2, y2 = x1 + int(w), y1 + int(h)
        # clamp to image bounds
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w_img, x2), min(h_img, y2)

        if use_align and 'keypoints' in f and f['keypoints']:
            try:
                crop = _align_by_keypoints_full(rgb_img, f['keypoints'], image_size)
            except Exception:
                m = int(margin_ratio * max(w, h))
                xa, ya = max(0, x1 - m), max(0, y1 - m)
                xb, yb = min(w_img, x2 + m), min(h_img, y2 + m)
                crop = rgb_img[ya:yb, xa:xb]
                crop = cv2.resize(crop, image_size)
        else:
            m = int(margin_ratio * max(w, h))
            xa, ya = max(0, x1 - m), max(0, y1 - m)
            xb, yb = min(w_img, x2 + m), min(h_img, y2 + m)
            crop = rgb_img[ya:yb, xa:xb]
            if crop.size == 0:
                continue
            crop = cv2.resize(crop, image_size)

        crops.append((crop, (x1, y1, x2 - x1, y2 - y1)))
    return crops

def load_dataset(root_dir: str, image_size: tuple[int, int], use_align: bool, margin_ratio: float, augment_times: int):
    """Traverse person folders -> embeddings, labels, paths. Optionally augment."""
    X, y, paths = [], [], []
    persons = sorted([d for d in os.listdir(root_dir) if os.path.isdir(os.path.join(root_dir, d))])
    if not persons:
        raise RuntimeError(f"No person folders found in {root_dir}")
    
    print(f"Processing {len(persons)} persons...")
    processed_count = 0
    skipped_count = 0
    
    for person in persons:
        pdir = os.path.join(root_dir, person)
        images = sorted(glob.glob(os.path.join(pdir, "*")))
        person_processed = False
        
        for ipath in images:
            # Try to load image with different methods
            bgr = cv2.imread(ipath)
            if bgr is None:
                # Try with PIL as fallback
                try:
                    from PIL import Image
                    pil_img = Image.open(ipath)
                    bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
                except:
                    print(f"Warning: Could not load image {ipath}")
                    skipped_count += 1
                    continue
            
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            crops = detect_and_align(rgb, image_size, use_align, margin_ratio)
            
            if not crops:
                # If no face detected, try using the whole image as fallback
                print(f"Warning: No face detected in {ipath}, using whole image")
                # Resize whole image to target size
                resized = cv2.resize(rgb, image_size)
                crop_rgb = resized
            else:
                crop_rgb, _ = crops[0]

            try:
                emb = embedder.embeddings([crop_rgb])[0]
                X.append(emb.astype("float32"))
                y.append(person)
                paths.append(ipath)
                processed_count += 1
                person_processed = True

                for _ in range(int(max(0, augment_times))):
                    aug = _apply_basic_augmentations(crop_rgb)
                    emb_aug = embedder.embeddings([aug])[0]
                    X.append(emb_aug.astype("float32"))
                    y.append(person)
                    paths.append(ipath + "#aug")
                    
            except Exception as e:
                print(f"Warning: Could not process {ipath}: {e}")
                skipped_count += 1
                continue
        
        if not person_processed:
            print(f"Warning: No images processed for person {person}")

    print(f"Successfully processed: {processed_count} images")
    print(f"Skipped: {skipped_count} images")
    
    if len(X) == 0:
        raise RuntimeError("No images could be processed!")
    
    X = np.asarray(X, dtype="float32")
    y = np.asarray(y)
    return X, y, paths

def make_docx_from_images(img_records, save_path):
    """
    img_records: list of dicts with keys:
      path, predictions (string), boxes (optional), scores (optional)
    """
    doc = Document()
    doc.add_heading('Face Recognition Results', 0)
    for rec in img_records:
        doc.add_heading(Path(rec["path"]).name, level=2)
        doc.add_paragraph(rec.get("predictions", ""))
        doc.add_picture(rec["annotated_path"], width=Inches(5.5))
    doc.save(save_path)

def train_and_save(
    dataset_dir: str,
    out_dir: str,
    model_path: str,
    image_size: tuple[int, int],
    use_align: bool,
    margin_ratio: float,
    augment_times: int,
    cv_folds: int,
    svm_kernels: list,
    c_values: list,
    gammas: list,
):
    print(f"\nScanning dataset: {dataset_dir}")
    X_all, y_all, _ = load_dataset(dataset_dir, image_size, use_align, margin_ratio, augment_times)
    print(f"Total faces: {len(X_all)} across {len(np.unique(y_all))} identities")

    # Filter classes with fewer than 2 samples (cannot stratify/CV reliably)
    classes, counts = np.unique(y_all, return_counts=True)
    valid_classes = set(classes[counts >= 2])
    if len(valid_classes) < len(classes):
        drop_count = int((y_all.size - np.isin(y_all, list(valid_classes)).sum()))
        print(f"WARNING: Dropping {drop_count} samples from classes with <2 images (insufficient for CV/holdout)")
    mask_valid = np.array([lbl in valid_classes for lbl in y_all])
    if mask_valid.any():
        X_all = X_all[mask_valid]
        y_all = y_all[mask_valid]

    if len(np.unique(y_all)) < 2:
        raise RuntimeError("Need at least 2 classes with >=2 images each to train a classifier.")

    out_encoder = LabelEncoder()
    y_all_enc = out_encoder.fit_transform(y_all)

    # Check if we have enough samples for stratified split
    n_classes = len(np.unique(y_all_enc))
    n_samples = len(y_all_enc)
    test_samples = int(0.2 * n_samples)
    
    if test_samples < n_classes:
        print(f"WARNING: Not enough samples for stratified split ({test_samples} test samples < {n_classes} classes). Using simple random split.")
        X_tr_raw, X_te_raw, y_tr, y_te = train_test_split(
            X_all, y_all_enc, test_size=0.2, random_state=42, stratify=None
        )
    else:
        X_tr_raw, X_te_raw, y_tr, y_te = train_test_split(
            X_all, y_all_enc, test_size=0.2, random_state=42, stratify=y_all_enc
        )
    print(f"Train: {X_tr_raw.shape[0]}  |  Test: {X_te_raw.shape[0]}")

    pipe = Pipeline([
        ("normalizer", Normalizer(norm='l2')),
        ("svc", SVC(probability=True, random_state=42))
    ])
    param_grid = {
        'svc__kernel': svm_kernels,
        'svc__C': c_values,
        'svc__gamma': gammas,
    }
    # Determine effective CV folds based on the smallest class size in TRAIN
    _, train_counts = np.unique(y_tr, return_counts=True)
    min_class_in_train = int(train_counts.min())
    eff_folds = int(min(cv_folds, min_class_in_train))

    if eff_folds >= 2:
        num_combos = len(svm_kernels) * len(c_values) * len(gammas)
        print(f"Running GridSearchCV with {eff_folds}-fold CV over {num_combos} combos …")
        cv = StratifiedKFold(n_splits=eff_folds, shuffle=True, random_state=42)
        gs = GridSearchCV(pipe, param_grid, cv=cv, n_jobs=-1, scoring='accuracy', refit=True, verbose=0)
        gs.fit(X_tr_raw, y_tr)
        best_pipe: Pipeline = gs.best_estimator_
        print(f"Best SVM params: {gs.best_params_}")
        print(f"CV best accuracy: {gs.best_score_ * 100:.2f}% (mean over {eff_folds}-fold)")
    else:
        print("WARNING: Too few train samples per class for cross-validation; training a default SVM (linear, C=1) without CV")
        best_pipe = Pipeline([
            ("normalizer", Normalizer(norm='l2')),
            ("svc", SVC(kernel='linear', C=1.0, probability=True, random_state=42))
        ])
        best_pipe.fit(X_tr_raw, y_tr)

    y_pred = best_pipe.predict(X_te_raw)
    acc = accuracy_score(y_te, y_pred)
    print(f"\nHoldout test accuracy (top-1): {acc*100:.2f}%")
    # Avoid noisy warnings when classes are many relative to samples
    if len(np.unique(y_te)) <= 0.5 * len(y_te):
        print("\nPer-class report:\n",
              classification_report(
                  y_te, 
                  y_pred,
                  labels=list(range(len(out_encoder.classes_))),
                  target_names=out_encoder.classes_,
                  zero_division=0
              ))
    else:
        print("\n(Per-class report skipped: too many classes relative to samples; consider more images per class.)")

    X_tr_norm = best_pipe.named_steps['normalizer'].transform(X_tr_raw)
    class_means = []
    for cid in range(len(out_encoder.classes_)):
        class_means.append(X_tr_norm[y_tr == cid].mean(axis=0))
    class_means = np.vstack(class_means)

    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(out_dir, "annotated"), exist_ok=True)

    bundle = {
        "pipeline": best_pipe,
        "label_encoder": out_encoder,
        "persons": out_encoder.classes_,
        "class_means": class_means,
        "config": {
            "image_size": image_size,
            "use_align": use_align,
            "margin_ratio": margin_ratio,
        }
    }
    joblib.dump(bundle, model_path)
    print(f"SUCCESS: Model saved to {model_path}")
    return bundle

# -----------------------------
# MULTI-FACE INFERENCE + RULES
# -----------------------------
def summarize_match(
    emb_raw: np.ndarray,
    proba_vec: np.ndarray,
    persons: np.ndarray,
    class_means: np.ndarray,
    normalizer: Normalizer,
    weight_svm: float,
    weight_sim: float,
):
    best_idx = int(np.argmax(proba_vec))
    best_name = persons[best_idx]
    best_prob = float(proba_vec[best_idx])

    if class_means is not None:
        # New format: use both SVM and cosine similarity
        emb_n = normalizer.transform([emb_raw])[0]
        sims = [cosine_similarity(emb_n, mu) for mu in class_means]
        best_sim = float(max(sims))
        
        total_w = max(1e-9, (weight_svm + weight_sim))
        combined = (weight_svm * best_prob + weight_sim * best_sim) / total_w
        combined = max(0.0, min(1.0, combined))
    else:
        # Old format: use only SVM probability
        best_sim = 0.0
        combined = best_prob
    
    return best_name, best_prob, best_sim, combined

def annotate_image(
    image_path: str,
    out_dir: str,
    image_size: tuple[int, int],
    use_align: bool,
    margin_ratio: float,
    pipeline: Pipeline,
    persons: np.ndarray,
    class_means: np.ndarray,
    weight_svm: float,
    weight_sim: float,
    threshold_unknown: float,
):
    bgr = cv2.imread(image_path)
    if bgr is None:
        return None
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    crops = detect_and_align(rgb, image_size, use_align, margin_ratio)
    if not crops:
        save_to = os.path.join(out_dir, Path(image_path).name)
        cv2.imwrite(save_to, bgr)
        return {
            "path": image_path,
            "annotated_path": save_to,
            "predictions": "No faces found."
        }

    normalizer: Normalizer = pipeline.named_steps['normalizer']
    lines = []
    for crop_rgb, (x, y, w, h) in crops:
        emb_raw = embedder.embeddings([crop_rgb])[0].astype("float32")
        proba = pipeline.predict_proba([emb_raw])[0]
        name, p_svm, sim, combined = summarize_match(
            emb_raw, proba, persons, class_means, normalizer, weight_svm, weight_sim
        )

        is_low = combined < threshold_unknown
        color = (0, 0, 255) if is_low else (0, 200, 0)
        label = f"{name if not is_low else 'Unknown'} | SVM:{p_svm*100:.1f}% | Sim:{sim*100:.1f}% | Match:{combined*100:.1f}%"
        cv2.rectangle(bgr, (x, y), (x + w, y + h), color, 2)
        cv2.putText(bgr, label, (x, max(15, y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        lines.append(label)

    save_to = os.path.join(out_dir, Path(image_path).name)
    cv2.imwrite(save_to, bgr)
    return {
        "path": image_path,
        "annotated_path": save_to,
        "predictions": "\n".join(lines)
    }

def run_inference_on_dir(
    test_dir: str,
    out_dir: str,
    model_bundle_path: str,
    weight_svm: float,
    weight_sim: float,
    threshold_unknown: float,
):
    bundle = joblib.load(model_bundle_path)
    
    # Handle both old and new model formats
    if "pipeline" in bundle:
        # New format
        pipeline = bundle["pipeline"]
        persons = bundle["persons"]
        class_means = bundle["class_means"]
        cfg = bundle.get("config", {})
        image_size = tuple(cfg.get("image_size", FACENET_SIZE_DEFAULT))
        use_align = bool(cfg.get("use_align", ALIGN_DEFAULT))
        margin_ratio = float(cfg.get("margin_ratio", MARGIN_RATIO_DEFAULT))
    else:
        # Old format (backward compatibility)
        clf = bundle["clf"]
        in_encoder = bundle["in_encoder"]
        out_encoder = bundle["out_encoder"]
        persons = bundle["persons"]
        
        # Create a simple pipeline for old format
        pipeline = Pipeline([
            ("normalizer", in_encoder),
            ("svc", clf)
        ])
        
        # For old format, we need to compute class means from training data
        # Since we don't have the original training data, we'll use a simple approach
        print("WARNING: Using old model format - class means not available, using SVM-only scoring")
        class_means = None
        image_size = FACENET_SIZE_DEFAULT
        use_align = ALIGN_DEFAULT
        margin_ratio = MARGIN_RATIO_DEFAULT

    os.makedirs(out_dir, exist_ok=True)
    ann_dir = os.path.join(out_dir, "annotated")
    os.makedirs(ann_dir, exist_ok=True)

    print(f"\nRunning inference on {test_dir} …")
    records = []
    
    # Handle single file vs directory
    if os.path.isfile(test_dir):
        all_imgs = [test_dir]
    else:
        all_imgs = []
        for root, _, files in os.walk(test_dir):
            for f in files:
                if f.lower().endswith((".jpg", ".jpeg", ".png")):
                    all_imgs.append(os.path.join(root, f))
    
    for ip in sorted(all_imgs):
        rec = annotate_image(
            ip, ann_dir, image_size, use_align, margin_ratio,
            pipeline, persons, class_means,
            weight_svm, weight_sim, threshold_unknown
        )
        if rec:
            records.append(rec)

    doc_path = os.path.join(out_dir, "results.docx")
    make_docx_from_images(records, doc_path)
    print(f" Annotated images: {ann_dir}")
    print(f" Document saved:   {doc_path}")


def parse_args():
    p = argparse.ArgumentParser(description="FaceNet + SVM pipeline with CV, tuning, and inference")
    p.add_argument('--mode', choices=['train', 'infer', 'both'], default='both')
    p.add_argument('--dataset_dir', default=DATASET_DIR_DEFAULT)
    p.add_argument('--test_dir', default=TEST_DIR_DEFAULT)
    p.add_argument('--out_dir', default=OUT_DIR_DEFAULT)
    p.add_argument('--model_path', default=MODEL_PATH_DEFAULT)
    p.add_argument('--image_size', type=int, nargs=2, default=FACENET_SIZE_DEFAULT)
    p.add_argument('--align', action='store_true', default=ALIGN_DEFAULT)
    p.add_argument('--no-align', dest='align', action='store_false')
    p.add_argument('--margin', type=float, default=MARGIN_RATIO_DEFAULT, help='bbox margin ratio, e.g., 0.2')
    p.add_argument('--augment', type=int, default=AUGMENT_DEFAULT, help='augmentations per image (0=off)')
    p.add_argument('--cv_folds', type=int, default=5)
    p.add_argument('--svm_kernels', nargs='+', default=['linear', 'rbf'])
    p.add_argument('--C', nargs='+', type=float, default=[0.1, 1, 10])
    p.add_argument('--gamma', nargs='+', default=['scale', 1e-3])
    p.add_argument('--w_svm', type=float, default=0.7)
    p.add_argument('--w_sim', type=float, default=0.3)
    p.add_argument('--threshold', type=float, default=UNKNOWN_THRESHOLD_DEF)
    return p.parse_args()


def main():
    args = parse_args()

    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(out_dir, "annotated"), exist_ok=True)

    if args.mode in ('train', 'both'):
        train_and_save(
            dataset_dir=args.dataset_dir,
            out_dir=out_dir,
            model_path=args.model_path,
            image_size=tuple(args.image_size),
            use_align=bool(args.align),
            margin_ratio=float(args.margin),
            augment_times=int(args.augment),
            cv_folds=int(args.cv_folds),
            svm_kernels=list(args.svm_kernels),
            c_values=list(args.C),
            gammas=list(args.gamma),
        )

    if args.mode in ('infer', 'both') and (os.path.isdir(args.test_dir) or os.path.isfile(args.test_dir)):
        run_inference_on_dir(
            test_dir=args.test_dir,
            out_dir=out_dir,    
            model_bundle_path=args.model_path,
            weight_svm=float(args.w_svm),
            weight_sim=float(args.w_sim),
            threshold_unknown=float(args.threshold),
        )

    print("\nDone.")


if __name__ == "__main__":
    main()
