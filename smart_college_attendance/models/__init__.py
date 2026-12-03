from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utc_now() -> datetime:
    """Returns current naive UTC datetime without Python 3.12+ deprecation warnings."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


from .user import User
from .academic import Course, ClassModel, Subject, TeacherAssignment
from .teacher import Teacher
from .student import Student
from .attendance import Attendance
from .whatsapp import WhatsAppLog
from .audit import AuditLog

__all__ = [
    "db",
    "utc_now",
    "User",
    "Course",
    "ClassModel",
    "Subject",
    "TeacherAssignment",
    "Teacher",
    "Student",
    "Attendance",
    "WhatsAppLog",
    "AuditLog"
]
