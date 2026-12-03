from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from .user import User
from .academic import Course, ClassModel, Subject, TeacherAssignment
from .teacher import Teacher
from .student import Student
from .attendance import Attendance
from .whatsapp import WhatsAppLog
from .audit import AuditLog

__all__ = [
    "db",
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
