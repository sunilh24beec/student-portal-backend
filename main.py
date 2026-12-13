from datetime import datetime
from typing import List, Optional

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import User, Event, Enrollment, Attendance
from schemas import (
    StudentRegister,
    StaffRegister,
    TokenResponse,
    EventCreate,
    CheckInOutRequest,
)
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    require_roles,
)
from face_utils import (
    save_upload_file,
    verify_face,
    is_within_geofence,
)


app = FastAPI(title="Campus Activity Attendance App")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


Base.metadata.create_all(bind=engine)


def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()


@app.post("/auth/register/student", response_model=TokenResponse)
def register_student(
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    usn: str = Form(...),
    face_image: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if get_user_by_email(db, email):
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )

    face_path = save_upload_file(face_image, "face")

    user = User(
        name=name,
        email=email,
        password_hash=hash_password(password),
        usn=usn,
        role="student",
        face_image=face_path,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "role": user.role,
        "user_id": user.id,
    }


@app.post("/auth/register/staff", response_model=TokenResponse)
def register_staff(
    data: StaffRegister,
    db: Session = Depends(get_db),
):
    if data.role not in ["coordinator", "event_head", "admin"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid staff role",
        )

    if get_user_by_email(db, data.email):
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "role": user.role,
        "user_id": user.id,
    }


@app.post("/auth/login", response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = get_user_by_email(db, form_data.username)

    if not user or not verify_password(
        form_data.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
        )

    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "role": user.role,
        "user_id": user.id,
    }


@app.get("/events", response_model=List[dict])
def list_events(db: Session = Depends(get_db)):
    events = db.query(Event).filter(
        Event.is_active == True
    ).all()

    return [
        {
            "id": event.id,
            "title": event.title,
            "description": event.description,
            "category": event.category,
            "start_time": event.start_time.isoformat(),
            "end_time": event.end_time.isoformat(),
            "venue_name": event.venue_name,
            "latitude": event.latitude,
            "longitude": event.longitude,
            "allowed_radius_meters": event.allowed_radius_meters,
            "created_by": event.created_by,
        }
        for event in events
    ]


@app.post("/events")
def create_event(
    event: EventCreate,
    user: User = Depends(
        require_roles("coordinator", "event_head", "admin")
    ),
    db: Session = Depends(get_db),
):
    if event.end_time <= event.start_time:
        raise HTTPException(
            status_code=400,
            detail="End time must be after start time",
        )

    new_event = Event(
        **event.model_dump(),
        created_by=user.id,
    )

    db.add(new_event)
    db.commit()
    db.refresh(new_event)

    return {
        "message": "Event created",
        "event_id": new_event.id,
    }


@app.put("/events/{event_id}")
def update_event(
    event_id: int,
    title: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    start_time: Optional[str] = Form(None),
    end_time: Optional[str] = Form(None),
    venue_name: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    allowed_radius_meters: Optional[float] = Form(None),
    user: User = Depends(
        require_roles("coordinator", "event_head", "admin")
    ),
    db: Session = Depends(get_db),
):
    event = db.query(Event).filter(
        Event.id == event_id
    ).first()

    if not event or not event.is_active:
        raise HTTPException(
            status_code=404,
            detail="Event not found",
        )

    if event.created_by != user.id and user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="You can update only events created by you",
        )

    if title:
        event.title = title

    if description:
        event.description = description

    if category:
        event.category = category

    if venue_name:
        event.venue_name = venue_name

    if latitude is not None:
        event.latitude = latitude

    if longitude is not None:
        event.longitude = longitude

    if allowed_radius_meters is not None:
        event.allowed_radius_meters = allowed_radius_meters

    if start_time:
        try:
            event.start_time = datetime.fromisoformat(
                start_time
            )
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Invalid start_time format. "
                    "Use YYYY-MM-DDTHH:MM:SS"
                ),
            )

    if end_time:
        try:
            event.end_time = datetime.fromisoformat(
                end_time
            )
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Invalid end_time format. "
                    "Use YYYY-MM-DDTHH:MM:SS"
                ),
            )

    if event.end_time <= event.start_time:
        raise HTTPException(
            status_code=400,
            detail="End time must be after start time",
        )

    db.commit()
    db.refresh(event)

    return {
        "message": "Event updated successfully",
        "event_id": event.id,
    }


@app.delete("/events/{event_id}")
def delete_event(
    event_id: int,
    user: User = Depends(
        require_roles("coordinator", "event_head", "admin")
    ),
    db: Session = Depends(get_db),
):
    event = db.query(Event).filter(
        Event.id == event_id
    ).first()

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Event not found",
        )

    if event.created_by != user.id and user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="You can delete only events created by you",
        )

    enrollments = db.query(Enrollment).filter(
        Enrollment.event_id == event_id
    ).all()

    for enrollment in enrollments:
        db.delete(enrollment)

    attendance_records = db.query(Attendance).filter(
        Attendance.event_id == event_id
    ).all()

    for attendance in attendance_records:
        db.delete(attendance)

    db.delete(event)
    db.commit()

    return {
        "message": "Event permanently deleted",
        "event_id": event_id,
    }


@app.post("/events/{event_id}/enroll")
def enroll_for_event(
    event_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "student":
        raise HTTPException(
            status_code=403,
            detail="Only students can enroll",
        )

    event = db.query(Event).filter(
        Event.id == event_id
    ).first()

    if not event or not event.is_active:
        raise HTTPException(
            status_code=404,
            detail="Event not found",
        )

    existing = db.query(Enrollment).filter(
        Enrollment.student_id == user.id,
        Enrollment.event_id == event_id,
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Already enrolled",
        )

    enrollment = Enrollment(
        student_id=user.id,
        event_id=event_id,
    )

    db.add(enrollment)
    db.commit()

    return {
        "message": "Enrolled successfully",
    }


@app.post("/attendance/checkin")
def check_in(
    event_id: int = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    live_face: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "student":
        raise HTTPException(
            status_code=403,
            detail="Only students can check in",
        )

    event = db.query(Event).filter(
        Event.id == event_id
    ).first()

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Event not found",
        )

    now = datetime.utcnow()

    if now < event.start_time or now > event.end_time:
        raise HTTPException(
            status_code=400,
            detail="Check-in is outside event time",
        )

    enrollment = db.query(Enrollment).filter(
        Enrollment.student_id == user.id,
        Enrollment.event_id == event_id,
    ).first()

    if not enrollment:
        raise HTTPException(
            status_code=403,
            detail="You are not enrolled in this event",
        )

    attendance = db.query(Attendance).filter(
        Attendance.student_id == user.id,
        Attendance.event_id == event_id,
    ).first()

    if attendance and attendance.checkin_time:
        raise HTTPException(
            status_code=400,
            detail="Already checked in",
        )

    if not user.face_image:
        raise HTTPException(
            status_code=400,
            detail="No enrolled face image found",
        )

    live_path = save_upload_file(live_face, "checkin")

    face_result = verify_face(
        user.face_image,
        live_path,
    )

    if not face_result.get("verified"):
        raise HTTPException(
            status_code=401,
            detail="Face verification failed",
        )

    inside, distance = is_within_geofence(
        event.latitude,
        event.longitude,
        latitude,
        longitude,
        event.allowed_radius_meters,
    )

    if not inside:
        raise HTTPException(
            status_code=403,
            detail=(
                f"You are {distance} m away "
                "from the event venue"
            ),
        )

    if not attendance:
        attendance = Attendance(
            student_id=user.id,
            event_id=event_id,
        )
        db.add(attendance)

    attendance.checkin_time = now
    attendance.checkin_latitude = latitude
    attendance.checkin_longitude = longitude
    attendance.checkin_face_verified = True
    attendance.status = "checked_in"

    db.commit()

    return {
        "message": "Check-in successful",
        "distance_meters": distance,
        "face_verified": True,
        "status": attendance.status,
    }


@app.post("/attendance/checkout")
def check_out(
    event_id: int = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    live_face: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role != "student":
        raise HTTPException(
            status_code=403,
            detail="Only students can check out",
        )

    attendance = db.query(Attendance).filter(
        Attendance.student_id == user.id,
        Attendance.event_id == event_id,
    ).first()

    if not attendance or not attendance.checkin_time:
        raise HTTPException(
            status_code=400,
            detail="Check in first",
        )

    if attendance.checkout_time:
        raise HTTPException(
            status_code=400,
            detail="Already checked out",
        )

    event = db.query(Event).filter(
        Event.id == event_id
    ).first()

    if not event:
        raise HTTPException(
            status_code=404,
            detail="Event not found",
        )

    live_path = save_upload_file(live_face, "checkout")

    face_result = verify_face(
        user.face_image,
        live_path,
    )

    if not face_result.get("verified"):
        raise HTTPException(
            status_code=401,
            detail="Face verification failed",
        )

    inside, distance = is_within_geofence(
        event.latitude,
        event.longitude,
        latitude,
        longitude,
        event.allowed_radius_meters,
    )

    if not inside:
        raise HTTPException(
            status_code=403,
            detail=(
                f"You are {distance} m away "
                "from the event venue"
            ),
        )

    attendance.checkout_time = datetime.utcnow()
    attendance.checkout_latitude = latitude
    attendance.checkout_longitude = longitude
    attendance.checkout_face_verified = True
    attendance.status = "present"

    db.commit()

    return {
        "message": (
            "Check-out successful. "
            "Attendance marked present."
        ),
        "distance_meters": distance,
        "face_verified": True,
        "status": attendance.status,
    }


@app.get("/attendance/my")
def my_attendance(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    records = db.query(Attendance).filter(
        Attendance.student_id == user.id
    ).all()

    return [
        {
            "event_id": record.event_id,
            "checkin_time": (
                record.checkin_time.isoformat()
                if record.checkin_time
                else None
            ),
            "checkout_time": (
                record.checkout_time.isoformat()
                if record.checkout_time
                else None
            ),
            "status": record.status,
        }
        for record in records
    ]


@app.get("/")
def home():
    return {
        "app": "Campus Activity Attendance App",
        "docs": "/docs",
    }