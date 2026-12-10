
from pathlib import Path
from ultralytics import YOLO


# --------------------------------------------------
# 1. MODEL CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "best.pt"

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

# Load trained YOLO model
model = YOLO(str(MODEL_PATH))


# --------------------------------------------------
# 2. POTHOLE DETECTION FUNCTION
# --------------------------------------------------

def detect_potholes(image_path, confidence=0.325):

    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    # Run YOLO prediction
    results = model.predict(
        source=str(image_path),
        conf=confidence,
        imgsz=800,
        verbose=False
    )

    result = results[0]

    # Get original image dimensions
    image_height, image_width = result.orig_shape
    image_area = image_width * image_height

    # Store individual detections
    detections = []

    # Initialize size counters
    size_summary = {
        "small": 0,
        "medium": 0,
        "large": 0
    }

    # --------------------------------------------------
    # 3. PROCESS EACH DETECTED POTHOLE
    # --------------------------------------------------

    for box in result.boxes:

        # Get bounding box coordinates
        x1, y1, x2, y2 = box.xyxy[0].tolist()

        # Get detection confidence
        score = float(box.conf[0])

        # Calculate bounding box width and height
        box_width = max(0, x2 - x1)
        box_height = max(0, y2 - y1)

        # Calculate bounding box area
        box_area = box_width * box_height

        # Calculate percentage of image occupied
        area_percentage = (
            (box_area / image_area) * 100
            if image_area > 0 else 0
        )

        # --------------------------------------------------
        # 4. CLASSIFY POTHOLE SIZE
        # --------------------------------------------------

        if area_percentage < 5:
            size = "Small"

        elif area_percentage <= 20:
            size = "Medium"

        else:
            size = "Large"

        # Update size counters
        size_summary[size.lower()] += 1

        # Store detection information
        detections.append({
            "class": "pothole",
            "confidence": round(score, 4),
            "size": size,
            "area_percentage": round(area_percentage, 2),
            "bbox": {
                "x1": round(x1, 2),
                "y1": round(y1, 2),
                "x2": round(x2, 2),
                "y2": round(y2, 2)
            }
        })

    # --------------------------------------------------
    # 5. TOTAL POTHOLE COUNT
    # --------------------------------------------------

    total_potholes = len(detections)

    # --------------------------------------------------
    # 6. DETERMINE OVERALL SEVERITY
    # --------------------------------------------------

    if total_potholes == 0:

        severity = "No potholes detected"

    elif (
        size_summary["large"] > 0
        or total_potholes >= 5
    ):

        severity = "High"

    elif (
        size_summary["medium"] > 0
        or total_potholes >= 3
    ):

        severity = "Moderate"

    else:

        severity = "Low"

    # --------------------------------------------------
    # 7. GENERATE ANNOTATED IMAGE
    # --------------------------------------------------

    annotated_image = result.plot()

    # --------------------------------------------------
    # 8. RETURN DETECTION RESULTS
    # --------------------------------------------------

    return {
        "total_potholes": total_potholes,
        "detections": detections,
        "size_summary": size_summary,
        "severity": severity,
        "annotated_image": annotated_image
    }
