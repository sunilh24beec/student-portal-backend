from datetime import datetime
from pydantic import BaseModel, EmailStr


class StudentRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    usn: str


class StaffRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str  # coordinator or event_head


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: int


class EventCreate(BaseModel):
    title: str
    description: str | None = None
    category: str
    start_time: datetime
    end_time: datetime
    venue_name: str
    latitude: float
    longitude: float
    allowed_radius_meters: float = 150


class CheckInOutRequest(BaseModel):
    event_id: int
    latitude: float
    longitude: float