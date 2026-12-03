from datetime import datetime
from . import db

class WhatsAppLog(db.Model):
    """WhatsApp notification delivery and audit record via Meta Cloud API."""
    __tablename__ = "whatsapp_logs"

    id = db.Column(db.Integer, primary_key=True)
    attendance_id = db.Column(db.Integer, db.ForeignKey("attendance.id", ondelete="SET NULL"), nullable=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_phone = db.Column(db.String(25), nullable=False, index=True)
    parent_name = db.Column(db.String(150), nullable=False)
    template_name = db.Column(db.String(100), nullable=False)
    message_id = db.Column(db.String(150), nullable=True)
    status = db.Column(db.Enum("SENT", "FAILED", "SKIPPED", name="whatsapp_status_enum"), default="SENT", nullable=False, index=True)
    request_payload = db.Column(db.Text, nullable=True)
    response_payload = db.Column(db.Text, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    retry_count = db.Column(db.Integer, default=0, nullable=False)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    __table_args__ = (
        db.Index("idx_wlog_student_sent", "student_id", "sent_at"),
    )

    # Relationships
    student = db.relationship("Student", back_populates="whatsapp_logs")
    attendance_record = db.relationship("Attendance", back_populates="whatsapp_logs")

    def __repr__(self):
        return f"<WhatsAppLog #{self.id} -> {self.recipient_phone} ({self.status})>"
