from datetime import datetime
from . import db

class Attendance(db.Model):
    """Daily class session attendance per student and subject."""
    __tablename__ = "attendance"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id", ondelete="RESTRICT"), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.Enum("PRESENT", "ABSENT", "LATE", name="attendance_status_enum"), default="PRESENT", nullable=False, index=True)
    remarks = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("student_id", "class_id", "subject_id", "attendance_date", name="uq_student_session_attendance"),
        db.Index("idx_att_date_class_subject", "attendance_date", "class_id", "subject_id"),
    )

    # Relationships
    student = db.relationship("Student", back_populates="attendances")
    class_group = db.relationship("ClassModel", back_populates="attendances")
    subject = db.relationship("Subject", back_populates="attendances")
    teacher = db.relationship("Teacher", back_populates="attendances_marked")
    whatsapp_logs = db.relationship("WhatsAppLog", back_populates="attendance_record", lazy="dynamic")

    def __repr__(self):
        return f"<Attendance Student:{self.student_id} Date:{self.attendance_date} Status:{self.status}>"
