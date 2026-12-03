from datetime import datetime
from . import db

class Teacher(db.Model):
    """Teacher profile details."""
    __tablename__ = "teachers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    employee_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(25), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    qualification = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = db.relationship("User", back_populates="teacher_profile")
    assignments = db.relationship("TeacherAssignment", back_populates="teacher", cascade="all, delete-orphan", lazy="dynamic")
    attendances_marked = db.relationship("Attendance", back_populates="teacher", lazy="dynamic")

    def __repr__(self):
        return f"<Teacher {self.employee_id}: {self.full_name}>"
