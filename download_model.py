
from huggingface_hub import hf_hub_download
import shutil
import os

print("Downloading pothole detection model...")

model_path = hf_hub_download(
    repo_id="Harisanth/Pothole-Finetuned-YOLOv8",
    filename="best.pt"
)

os.makedirs("models", exist_ok=True)

shutil.copy(model_path, "models/best.pt")

print("Model downloaded successfully!")
print("Saved at: models/best.pt")
