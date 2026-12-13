import os
import uuid
from geopy.distance import geodesic
from deepface import DeepFace

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def save_upload_file(upload_file, prefix="file"):
    extension = os.path.splitext(upload_file.filename)[1] or ".jpg"
    filename = f"{prefix}_{uuid.uuid4().hex}{extension}"
    path = os.path.join(UPLOAD_DIR, filename)

    with open(path, "wb") as f:
        f.write(upload_file.file.read())

    return path


def verify_face(enrolled_image_path: str, live_image_path: str):
    try:
        result = DeepFace.verify(
            img1_path=enrolled_image_path,
            img2_path=live_image_path,
            model_name="VGG-Face",
            enforce_detection=False,
            detector_backend="opencv"
        )

        return {
            "verified": bool(result["verified"]),
            "distance": float(result["distance"]),
            "threshold": float(result["threshold"])
        }
    except Exception as error:
        return {
            "verified": False,
            "error": str(error)
        }


def is_within_geofence(
    event_latitude: float,
    event_longitude: float,
    student_latitude: float,
    student_longitude: float,
    allowed_radius_meters: float
):
    distance = geodesic(
        (event_latitude, event_longitude),
        (student_latitude, student_longitude)
    ).meters

    return distance <= allowed_radius_meters, round(distance, 2)