import sys
from pathlib import Path

PROJECT_DIR = Path.cwd()
sys.path.insert(0, str(PROJECT_DIR / "Deep learning"))

from detector import detect_potholes

image_path = (
    PROJECT_DIR
    / "Datasets"
    / "archive"
    / "yolo_dataset"
    / "images"
    / "test"
    / "img-238.jpg"
)

output = detect_potholes(image_path)

print("Total potholes:", output["total_potholes"])
print("Detections:", output["detections"])
