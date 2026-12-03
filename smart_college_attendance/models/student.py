from datetime import datetime
from . import db

class Student(db.Model):
    """Student master record with parent WhatsApp contact and consent."""
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    student_id_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(150), nullable=False)
    roll_number = db.Column(db.String(50), nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False, index=True)
    parent_name = db.Column(db.String(150), nullable=False)
    parent_phone = db.Column(db.String(25), nullable=False)
    whatsapp_consent = db.Column(db.Boolean, default=True, nullable=False)
    admission_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.Enum("Active", "Inactive", "Suspended", name="student_status_enum"), default="Active", nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("class_id", "roll_number", name="uq_class_roll_number"),
    )

    # Relationships
    course = db.relationship("Course", back_populates="students")
    class_group = db.relationship("ClassModel", back_populates="students")
    attendances = db.relationship("Attendance", back_populates="student", cascade="all, delete-orphan", lazy="dynamic")
    whatsapp_logs = db.relationship("WhatsAppLog", back_populates="student", cascade="all, delete-orphan", lazy="dynamic")

    @property
    def clean_parent_phone(self):
        """Sanitizes phone number for WhatsApp E.164 standard without plus."""
        digits = "".join(filter(str.isdigit, self.parent_phone or ""))
        return digits

    def __repr__(self):
        return f"<Student {self.roll_number} - {self.full_name}>"
