from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, DateTime,
    ForeignKey, Boolean, UniqueConstraint
)
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    usn = Column(String, unique=True, nullable=True)
    role = Column(String, default="student")

    # student, coordinator, event_head, admin
    face_image = Column(String, nullable=True)


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=True)
    category = Column(String, nullable=False)

    # hackathon, NSS, NCC, sports, cultural, technical, other
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)

    venue_name = Column(String, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)

    allowed_radius_meters = Column(Float, default=150)
    created_by = Column(Integer, ForeignKey("users.id"))
    is_active = Column(Boolean, default=True)

    creator = relationship("User")


class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"))
    event_id = Column(Integer, ForeignKey("events.id"))

    student = relationship("User")
    event = relationship("Event")

    __table_args__ = (
        UniqueConstraint("student_id", "event_id"),
    )


class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"))
    event_id = Column(Integer, ForeignKey("events.id"))

    checkin_time = Column(DateTime, nullable=True)
    checkout_time = Column(DateTime, nullable=True)

    checkin_latitude = Column(Float, nullable=True)
    checkin_longitude = Column(Float, nullable=True)
    checkout_latitude = Column(Float, nullable=True)
    checkout_longitude = Column(Float, nullable=True)

    checkin_face_verified = Column(Boolean, default=False)
    checkout_face_verified = Column(Boolean, default=False)

    status = Column(String, default="pending")

    # pending, present, absent
    student = relationship("User")
    event = relationship("Event")

    __table_args__ = (
        UniqueConstraint("student_id", "event_id"),
    )