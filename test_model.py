
from ultralytics import YOLO
import os

model_path = os.path.join("models", "best.pt")

print("Loading pothole detection model...")

model = YOLO(model_path)

print("Model loaded successfully!")
print("Available classes:", model.names)
