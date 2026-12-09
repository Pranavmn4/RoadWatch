
from pathlib import Path
from ultralytics import YOLO


# Get the directory containing this Python file
BASE_DIR = Path(__file__).resolve().parent

# Locate the trained YOLO model
MODEL_PATH = BASE_DIR / "models" / "best.pt"

# Check whether the model file exists
if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

# Load the trained model once
model = YOLO(str(MODEL_PATH))


def detect_potholes(image_path, confidence=0.325):
    """
    Detect potholes in an image.

    Returns the number of detections, their confidence scores,
    bounding boxes, and an annotated image.
    """

    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    # Run YOLO inference
    results = model.predict(
        source=str(image_path),
        conf=confidence,
        imgsz=800,
        verbose=False
    )

    result = results[0]
    detections = []

    # Extract detection information
    for box in result.boxes:
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        score = float(box.conf[0])

        detections.append({
            "class": "pothole",
            "confidence": round(score, 4),
            "bbox": {
                "x1": round(x1, 2),
                "y1": round(y1, 2),
                "x2": round(x2, 2),
                "y2": round(y2, 2)
            }
        })

    # Draw bounding boxes on the image
    annotated_image = result.plot()

    return {
        "total_potholes": len(detections),
        "detections": detections,
        "annotated_image": annotated_image
    }
